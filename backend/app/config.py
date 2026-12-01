import os
import sys
import socket
import logging
import secrets
import stat
import tempfile
from pathlib import Path
from typing import Mapping, Optional
from dotenv import load_dotenv
import platformdirs
from pydantic_settings import BaseSettings
from logging.handlers import RotatingFileHandler

# Load environment variables
load_dotenv()

# --- 1. Logging Setup (Immediate) ---
logger = logging.getLogger("PromptArchitect")
logger.setLevel(logging.INFO)
console_handler = logging.StreamHandler(sys.stderr)
console_handler.setFormatter(
    logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
)
logger.addHandler(console_handler)

# --- 2. Persistent Directory Setup ---
APP_NAME = "prompt_architect"
APP_AUTHOR = "Carlos"

try:
    DATA_DIR = Path(platformdirs.user_data_dir(APP_NAME, APP_AUTHOR))
except Exception:
    DATA_DIR = Path.home() / ".prompt_architect"

DATABASE_PATH = DATA_DIR / "prompt_library.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"
LOG_FILE = DATA_DIR / "backend.log"
PID_FILE = DATA_DIR / ".pa-backend.pid"
PROFILES_DIR = DATA_DIR / "profiles"


def _secure_data_dir(path: Path) -> None:
    """
    Enforce that the secrets root is owned by the current user and private.

    Per-file 0600 is not enough if another user can modify the directory: they
    could replace `.system_key` and forge local signatures. So the directory
    itself is part of the trust boundary. On POSIX we tighten it to 0700 and
    refuse to run if it belongs to someone else.
    """
    if os.name == "nt":
        return
    try:
        st = path.stat()
    except OSError as exc:
        raise RuntimeError(
            f"Data directory {path} is not accessible: {exc}"
        ) from exc
    if not stat.S_ISDIR(st.st_mode):
        raise RuntimeError(f"Data directory {path} is not a directory")
    if st.st_uid != os.geteuid():
        raise RuntimeError(
            f"Data directory {path} is owned by uid {st.st_uid}, not the current "
            f"user ({os.geteuid()}). Refusing to use it as the secrets root."
        )

    desired = 0o700
    if stat.S_IMODE(st.st_mode) != desired:
        try:
            os.chmod(path, desired)
        except OSError as exc:
            raise RuntimeError(
                f"Could not restrict permissions on {path} to 0700: {exc}"
            ) from exc
        logger.info("Restricted data directory %s to 0700", path)

    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise RuntimeError(
            f"Data directory {path} is not private (mode "
            f"{stat.S_IMODE(path.stat().st_mode):o}); refusing to store secrets."
        )


def _harden_private_file(path: Path) -> None:
    """Ensure an existing secret file is owned by us and mode 0600."""
    if os.name == "nt" or not path.exists():
        return
    st = path.stat()
    if st.st_uid != os.geteuid():
        raise RuntimeError(
            f"Secret file {path} is owned by uid {st.st_uid}, not the current "
            f"user ({os.geteuid()})."
        )
    if stat.S_IMODE(st.st_mode) != 0o600:
        try:
            os.chmod(path, 0o600)
        except OSError as exc:
            raise RuntimeError(
                f"Could not restrict permissions on {path} to 0600: {exc}"
            ) from exc


try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
except Exception as e:
    logger.critical(f"Could not create data directories at {DATA_DIR}. Error: {e}")

_secure_data_dir(DATA_DIR)

# File Handler
try:
    file_handler = RotatingFileHandler(
        LOG_FILE, mode="a", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    logger.addHandler(file_handler)
except Exception as e:
    logger.warning(f"Could not set up file logging at {LOG_FILE}. Error: {e}")


def _atomic_write_private(path: Path, value: str) -> None:
    """
    Atomically write a secret file with restrictive permissions from creation.

    Uses mkstemp in the target directory + os.replace, so:
      - the file never exists with looser permissions (unlike write-then-chmod),
      - readers never observe a partially written secret,
      - updating an existing file works (no O_EXCL conflict).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", text=True
    )
    try:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def get_or_create_system_key() -> str:
    env_key = os.getenv("PA_SYSTEM_KEY")
    if env_key:
        return env_key

    key_file = DATA_DIR / ".system_key"
    if key_file.exists():
        _harden_private_file(key_file)
        return key_file.read_text().strip()

    new_key = secrets.token_urlsafe(32)
    try:
        _atomic_write_private(key_file, new_key)
    except Exception as e:
        logger.warning(f"Could not save system key. {e}")
    return new_key


SYSTEM_KEY = get_or_create_system_key()


# --- 2b. Groq API Key (backend-side, at rest) ---
# The key is stored as a 0600 file inside the OS data dir (same trust model as
# .system_key). The frontend must NOT round-trip the key per request: it pushes
# it once via POST /settings/groq and afterwards the backend serves /generate
# using settings.GROQ_API_KEY. Env var (if set) always takes precedence.
GROQ_KEY_FILE = DATA_DIR / ".groq_key"


def load_groq_key() -> Optional[str]:
    if not GROQ_KEY_FILE.exists():
        return None
    try:
        _harden_private_file(GROQ_KEY_FILE)
    except RuntimeError as exc:
        # A foreign-owned key file is not trusted; ignore it and let the user
        # re-enter the key (which recreates it with safe ownership/mode).
        logger.error("Refusing to load Groq key: %s", exc)
        return None
    value = GROQ_KEY_FILE.read_text().strip()
    return value or None


def save_groq_key(key: str) -> None:
    _atomic_write_private(GROQ_KEY_FILE, key)


def clear_groq_key() -> None:
    try:
        GROQ_KEY_FILE.unlink(missing_ok=True)
    except Exception as e:
        logger.warning(f"Could not remove Groq key file. {e}")


# --- 3. Ollama Connectivity Check ---
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "300"))


def check_ollama_status(
    host: str = "127.0.0.1", port: int = 11434, timeout: float = 3.0
) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


OLLAMA_ONLINE = check_ollama_status()


# --- 4. Settings Class ---
def _resolve_auth_required(env: Mapping[str, str]) -> bool:
    """
    Decide whether private endpoints require the capability token.

    Fail closed by default. `PA_DEV=1` is an explicit, documented exception for
    browser-only development, but it is ignored when the process runs inside a
    packaged app (`PA_PACKAGED=1`, injected by the Tauri shell), so a stray
    environment variable cannot disable auth in a distributed build.
    """
    if env.get("PA_PACKAGED") == "1":
        return True
    return env.get("PA_DEV") != "1"


class Settings:
    BACKEND_DIR: Path = Path(__file__).resolve().parent.parent
    PROJECT_ROOT: Path = BACKEND_DIR.parent
    DATA_DIR: Path = DATA_DIR
    DB_PATH: Path = DATABASE_PATH
    LOG_FILE: Path = LOG_FILE
    PID_FILE: Path = PID_FILE
    PROFILES_DIR: Path = PROFILES_DIR
    LEGACY_LIBRARY_PATH: Path = BACKEND_DIR / "app" / "prompt_library.json"

    # Env var takes precedence; otherwise load the 0600 key file the
    # frontend pushed via POST /settings/groq. Never logged, never echoed
    # back to the UI — only a boolean `groq_configured` is exposed.
    GROQ_API_KEY: Optional[str] = (
        os.getenv("GROQ_API_KEY") or load_groq_key()
    )
    SYSTEM_KEY: str = SYSTEM_KEY
    ENV: str = os.getenv("PA_ENV", "production")
    # Per-instance capability token for private endpoints. Delivered to the
    # Tauri shell via stdout (PA_TOKEN=...) and then over Tauri IPC only —
    # never through an HTTP discovery endpoint. PA_DEV=1 is the explicit,
    # documented exception for browser-only development.
    CAPABILITY_TOKEN: str = os.getenv("PA_CAPABILITY_TOKEN") or secrets.token_urlsafe(32)
    PACKAGED: bool = os.getenv("PA_PACKAGED") == "1"
    DEV_MODE: bool = os.getenv("PA_DEV") == "1" and not PACKAGED
    AUTH_REQUIRED: bool = _resolve_auth_required(os.environ)
    OLLAMA_ONLINE: bool = OLLAMA_ONLINE
    OLLAMA_TIMEOUT: float = float(os.getenv("OLLAMA_TIMEOUT", "300"))
    OLLAMA_HOST: str = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    # Reserved flag: MicroVM tribunal is experimental and NOT wired into /generate.
    # Setting this only surfaces a clear log warning; it does not enable Firecracker.
    ENABLE_TRIBUNAL: bool = os.getenv("KAYAB_ENABLE_TRIBUNAL", "0") in (
        "1",
        "true",
        "TRUE",
        "yes",
    )
    APP_VERSION: str = "1.0.3"

    PROFILES_PATH: Path = BACKEND_DIR / "app" / "profiles.yml"
    MODEL_PROFILES_PATH: Path = BACKEND_DIR / "model_profiles.yml"


settings = Settings()


# --- 5. KAYAB Cognitive Configuration ---
class KayabSettings(BaseSettings):
    # Primary model strategy (informational for now; /generate uses the
    # user-selected model). Must be a model this machine can actually load:
    # 7B-class models do not fit in RAM on an 8 GB machine (Ollama declines
    # the load), so the primary is 3B and the fallback 0.5B.
    MODEL_PRIMARY: str = "qwen2.5-coder:3b"
    MODEL_FALLBACK: str = "qwen2.5:0.5b"

    PID_OPT_IN: bool = False
    PID_KP: float = 1.0
    PID_KI: float = 0.1
    PID_KD: float = 0.05
    PID_INTEGRAL_LIMIT: float = 5.0

    MAX_LATENCY_MS: float = 5000.0
    MIN_TEMP: float = 0.1
    MAX_TEMP: float = 0.8

    model_config = {"env_prefix": "KAYAB_"}


kayab_settings = KayabSettings()

logger.info("Config loaded. Data Dir: %s", DATA_DIR)
logger.info("Ollama Online: %s", OLLAMA_ONLINE)
logger.info(
    "KAYAB Model Strategy: Primary=%s, Fallback=%s",
    kayab_settings.MODEL_PRIMARY,
    kayab_settings.MODEL_FALLBACK,
)
logger.info(
    "PID Controller: %s",
    "ENABLED" if kayab_settings.PID_OPT_IN else "DISABLED (Default)",
)
if settings.ENABLE_TRIBUNAL:
    logger.warning(
        "KAYAB_ENABLE_TRIBUNAL is set, but tribunal is experimental and NOT wired "
        "into the /generate hot path in %s. Flag is reserved for future use.",
        settings.APP_VERSION,
    )
else:
    logger.info(
        "Tribunal: not wired (RC default). App version: %s", settings.APP_VERSION
    )
