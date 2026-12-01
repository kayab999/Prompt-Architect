import os
import atexit
import hmac
import logging
import signal
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.db import init_db
from app.api_router import router as api_router

# Defensive cap on the raw HTTP request body. The per-field Pydantic limit
# (USER_INPUT_MAX_LENGTH) is the primary guard; this middleware protects
# every endpoint against oversized payloads before parsing (DoS / RAM).
MAX_REQUEST_BODY_BYTES = 1 * 1024 * 1024  # 1 MiB


class RequestSizeLimitMiddleware:
    """
    Pure ASGI middleware that counts the bytes actually received, so the cap
    also applies to chunked bodies and requests without Content-Length.
    (A Content-Length header, when present, is used for a fast reject.)
    """

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        declared = headers.get("content-length")
        if declared is not None:
            try:
                if int(declared) > self.max_bytes:
                    return await self._reject(send)
            except ValueError:
                pass

        # Buffer the body ourselves (bounded) so the cap is enforced on the
        # bytes actually received — works for chunked bodies with no
        # Content-Length. FastAPI turns exceptions raised during body reads
        # into 400s, so we must reject before invoking the app.
        messages = []
        received = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] == "http.disconnect":
                break
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    return await self._reject(send)
                if not message.get("more_body", False):
                    break

        index = 0

        async def replay_receive():
            nonlocal index
            if index < len(messages):
                message = messages[index]
                index += 1
                return message
            return await receive()

        await self.app(scope, replay_receive, send)

    @staticmethod
    async def _reject(send):
        body = b'{"detail":"Request body too large (max 1 MiB)."}'
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


class CapabilityTokenMiddleware:
    """
    Fail-closed authentication for private endpoints.

    The token is generated per sidecar instance and handed to the Tauri shell
    over stdout/IPC. /health and /status stay public for discovery. PA_DEV=1
    disables the check explicitly (browser-only development).
    """

    PUBLIC_PATHS = frozenset({"/health", "/status"})

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not getattr(settings, "AUTH_REQUIRED", True):
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if path in self.PUBLIC_PATHS:
            return await self.app(scope, receive, send)

        # CORS preflight carries no custom headers by design; let the CORS
        # middleware answer it, otherwise browser dev would be locked out.
        if scope.get("method") == "OPTIONS":
            return await self.app(scope, receive, send)

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        supplied = headers.get("x-pa-token", "")
        expected = getattr(settings, "CAPABILITY_TOKEN", "") or ""
        if not supplied or not expected or not hmac.compare_digest(
            supplied, expected
        ):
            body = b'{"detail":"Missing or invalid capability token."}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        return await self.app(scope, receive, send)


logger = logging.getLogger("app.main")


def cleanup_pid():
    """Removes the PID file on shutdown."""
    if settings.PID_FILE.exists():
        settings.PID_FILE.unlink(missing_ok=True)
        logger.info("Removed PID file.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup logic
    logger.info("🚀 Starting Prompt Architect / Kayab Backend...")

    init_db()
    logger.info("Database initialized.")

    yield

    # Shutdown logic
    logger.info("Shutting down...")
    cleanup_pid()


# Register atexit as a safety fallback
atexit.register(cleanup_pid)

app = FastAPI(title="Prompt Architect API", version=settings.APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:1420",
        "tauri://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(CapabilityTokenMiddleware)

# Mount all API routes
app.include_router(api_router)


@app.post("/shutdown")
async def shutdown(x_shutdown_key: str = Header(None)):
    """Graceful shutdown endpoint authenticated by SYSTEM_KEY."""
    if not x_shutdown_key or x_shutdown_key != settings.SYSTEM_KEY:
        raise HTTPException(status_code=403, detail="Invalid shutdown key")

    logger.info("Shutdown requested via API.")
    # Delayed signal-based exit allows response to be sent and cleanup to run
    import threading
    import time

    def delayed_exit():
        time.sleep(0.5)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=delayed_exit).start()
    return {"status": "ok", "message": "Shutting down..."}


@app.get("/status")
async def get_status():
    return {"status": "online", "version": settings.APP_VERSION}


@app.get("/health")
async def health():
    return {"status": "healthy"}
