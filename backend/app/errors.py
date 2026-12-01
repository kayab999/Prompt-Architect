"""Shared error taxonomy for provider calls and API responses."""


class ProviderError(Exception):
    """Upstream provider failed (transport, HTTP error, invalid response)."""

    def __init__(self, provider: str, message: str):
        self.provider = provider
        self.message = message
        super().__init__(f"{provider}: {message}")


class ProviderTimeout(ProviderError):
    """Upstream provider exceeded its time budget."""
