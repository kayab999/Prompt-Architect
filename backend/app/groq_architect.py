import logging
from typing import Any, Dict, List
from .architect import (
    Architect,  # Import the base class
    field_value,
    normalize_groq_completion,
)
from .errors import ProviderError

logger = logging.getLogger(__name__)

class GroqArchitect(Architect): # Inherit from Architect
    """Wraps Groq API for draft generation, matching the Architect interface."""

    def __init__(self, model_name: str = "openai/gpt-oss-120b", api_key: str | None = None):
        super().__init__(model_name=model_name) # Call parent constructor
        from groq import AsyncGroq
        
        self.client = AsyncGroq(api_key=api_key)
        logger.info("Initialized GroqArchitect for model: %s", self.model_id)

    async def generate(
        self,
        context: str,
        *,
        system: str = "",
        options: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """Generates a draft prompt using Groq."""
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": context})

            params: Dict[str, Any] = {
                "model": self.model_id,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 4096,
            }
            if options:
                allowed = ("temperature", "top_p", "max_tokens", "stop")
                params.update(
                    {
                        k: v
                        for k, v in options.items()
                        if k in allowed and v is not None
                    }
                )

            response = await self.client.chat.completions.create(**params)

            # Validate the response structure BEFORE indexing choices: an empty
            # or malformed `choices` list is a provider error, never an empty
            # successful generation.
            choices = field_value(response, "choices")
            if not isinstance(choices, (list, tuple)) or not choices:
                raise ProviderError("groq", "empty choices in response")
            choice = choices[0]
            message = field_value(choice, "message")
            if message is None:
                raise ProviderError("groq", "missing message in response")

            text = field_value(message, "content") or ""
            raw_finish_reason = field_value(choice, "finish_reason")
            completion = normalize_groq_completion(raw_finish_reason)

            usage = field_value(response, "usage")
            prompt_tokens = (
                field_value(usage, "prompt_tokens")
                if usage
                else len(context) // 4
            )
            completion_tokens = (
                field_value(usage, "completion_tokens")
                if usage
                else len(text) // 4
            )

            return {
                "raw_text": text,
                "token_usage": {
                    "prompt": prompt_tokens,
                    "completion": completion_tokens,
                    "total": prompt_tokens + completion_tokens,
                },
                "confidence": 0.9,
                "completion": completion,
            }
        except ProviderError:
            raise
        except Exception as e:
            logger.error("Groq generation failed: %s: %s", type(e).__name__, e)
            raise ProviderError("groq", f"{type(e).__name__}: {e}") from e

    async def list_models(self) -> List[str]:
        """
        Lists available Groq models (static catalog, kept in sync with
        mcp_adapter.GROQ_MODELS — the authoritative list).
        """
        from .mcp_adapter import GROQ_MODELS

        return list(GROQ_MODELS)

    async def health_check(self) -> bool:
        """
        Performs a health check by attempting a simple API call (e.g., listing models).
        """
        try:
            await self.list_models() # A simple call to check connectivity
            return True
        except Exception:
            return False
