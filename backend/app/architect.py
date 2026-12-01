"""
An abstract base class for LLM architects.

Concrete implementations should handle communication with specific LLM providers
(e.g., Ollama, Groq, OpenAI).
"""

from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

# ---------- Completion contract (F-03A) ----------
# Every Architect.generate() result MUST include a "completion" dict matching
# models.CompletionInfo. The pipeline treats a missing/invalid contract as an
# internal error (500 + incident id), never as an approval or a functional
# rejection. Normalization is fail-closed: only an explicit clean stop is
# accepted as complete.

KNOWN_REASONS = frozenset(
    {"stop", "length", "content_filter", "timeout", "error", "unknown"}
)

# Provider-specific spellings mapped to the authorized enum.
_REASON_ALIASES = {
    "end_turn": "stop",
    "eos": "stop",
    "stop_sequence": "stop",
    "max_tokens": "length",
    "max_completion_tokens": "length",
    "safety": "content_filter",
}


def field_value(obj: Any, name: str, default: Any = None) -> Any:
    """Read a field from an SDK object or a plain dict uniformly."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def coerce_done(raw: Any) -> Optional[bool]:
    """
    Coerce an Ollama `done` value to bool.

    Accepts bool, "true"/"false"/"1"/"0"/"yes"/"no" and int 0/1. Anything else
    (including invalid strings) returns None, which callers treat as an
    invalid/absent signal.
    """
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("true", "1", "yes"):
            return True
        if low in ("false", "0", "no"):
            return False
        return None
    if isinstance(raw, int) and raw in (0, 1):
        return bool(raw)
    return None


def coerce_reason(raw: Any) -> str:
    """Normalize a provider finish reason to the authorized enum."""
    if raw is None:
        return "unknown"
    reason = str(raw).strip().lower()
    if reason in KNOWN_REASONS:
        return reason
    return _REASON_ALIASES.get(reason, "unknown")


def coerce_provider_reason(raw: Any) -> Optional[str]:
    """Preserve the original provider value as str; None stays None."""
    if raw is None:
        return None
    return str(raw)


def _completion(
    completed: bool, reason: str, provider_reason: Optional[str], signal_present: bool
) -> Dict[str, Any]:
    return {
        "completed": completed,
        "reason": reason,
        "provider_reason": provider_reason,
        "signal_present": signal_present,
    }


def normalize_ollama_completion(
    raw_done: Any, raw_done_reason: Any
) -> Dict[str, Any]:
    """
    Normalize Ollama `done` / `done_reason` into a CompletionInfo-shaped dict.

    `signal_present` is computed on the raw values BEFORE normalization.
    """
    signal_present = raw_done is not None or raw_done_reason is not None
    provider_reason = coerce_provider_reason(raw_done_reason)

    if not signal_present:
        return _completion(False, "unknown", None, False)

    done = coerce_done(raw_done)
    reason = coerce_reason(raw_done_reason)

    if done is None:
        # Unexpected/invalid `done` value: fail closed.
        return _completion(False, "unknown", provider_reason, True)

    if done:
        # done=True with no reason (or an empty one) is a valid clean stop.
        if raw_done_reason is None or (
            isinstance(raw_done_reason, str) and not raw_done_reason.strip()
        ):
            return _completion(True, "stop", provider_reason, True)
        if reason == "stop":
            return _completion(True, "stop", provider_reason, True)
        # length / content_filter / unknown: not a complete generation.
        return _completion(False, reason, provider_reason, True)

    # done=False: only an explicit length/content_filter reason is trusted;
    # done=False + reason="stop" is inconsistent → unknown.
    if reason in ("length", "content_filter"):
        return _completion(False, reason, provider_reason, True)
    return _completion(False, "unknown", provider_reason, True)


def normalize_groq_completion(raw_finish_reason: Any) -> Dict[str, Any]:
    """Normalize Groq `finish_reason` into a CompletionInfo-shaped dict."""
    signal_present = raw_finish_reason is not None
    if not signal_present:
        return _completion(False, "unknown", None, False)
    reason = coerce_reason(raw_finish_reason)
    return _completion(
        reason == "stop",
        reason,
        coerce_provider_reason(raw_finish_reason),
        True,
    )


class Architect:
    """
    Abstract base class for LLM architects.

    Concrete implementations are responsible for interacting with specific LLM
    providers, handling model selection, API calls, and response parsing.
    """

    def __init__(self, model_name: str = "default-model"):
        self.model_id = model_name
        logger.info(f"Initializing Architect for model: {self.model_id}")

    async def generate(
        self,
        context: str,
        *,
        system: str = "",
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Generates a draft prompt using the wrapped LLM.

        Args:
            context: The user-side prompt or context for the LLM.
            system: Optional system message. When empty, providers receive a
                single user message (required for DeepSeek-R1 family).
            options: Optional provider-specific sampling parameters
                (temperature, top_p, top_k, stop, num_ctx, num_predict...).

        Returns:
            A dictionary containing the generated text, token usage, confidence
            and the completion contract. Example:
            {
                "raw_text": "Generated prompt string...",
                "token_usage": {"prompt": 100, "completion": 200, "total": 300},
                "confidence": 0.85,
                "error": None,  # or an error string if applicable
                "completion": {
                    "completed": True,
                    "reason": "stop",
                    "provider_reason": "stop",
                    "signal_present": True,
                },
            }

            The "completion" key is MANDATORY. Its absence is an internal
            contract violation (the pipeline answers 500 + incident id), not a
            functional rejection. See models.CompletionInfo.
        """
        raise NotImplementedError("Subclasses must implement the 'generate' method.")

    async def list_models(self) -> List[str]:
        """
        Lists available models for this architect.
        This method might be optional depending on the architect's nature.
        """
        logger.warning("list_models not implemented for this architect.")
        return []

    async def health_check(self) -> bool:
        """
        Performs a health check on the LLM backend.
        Returns True if healthy, False otherwise.
        """
        logger.warning("health_check not implemented for this architect.")
        return False

    async def disconnect(self):
        """
        Clean up any resources or connections.
        """
        logger.info(f"Disconnecting Architect for model: {self.model_id}")
        pass
