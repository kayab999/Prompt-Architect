"""F-03A — provider completion contract.

U1-U24 exercise the pure normalizers in app.architect.
I1-I11 exercise the REAL adapters over mocked HTTP transports (the SDK still
parses the HTTP response; no adapter method is mocked).

Contract summary:
  - Only an explicit clean stop is `completed=True`.
  - Missing, unknown or inconsistent signals are fail-closed (`completed=False`).
  - `signal_present` is computed on the raw provider values before normalizing.
  - `provider_reason` preserves the raw value as str, with None kept as None.
"""

import asyncio

import httpx
import ollama
import pytest
from groq import AsyncGroq

from app.architect import (
    coerce_done,
    coerce_provider_reason,
    coerce_reason,
    normalize_groq_completion,
    normalize_ollama_completion,
)
from app.errors import ProviderError, ProviderTimeout
from app.groq_architect import GroqArchitect
from app.ollama_architect import OllamaArchitect

_MISSING = object()


def _assert_completion(
    completion,
    *,
    completed,
    reason,
    signal_present,
    provider_reason,
):
    assert completion["completed"] is completed
    assert completion["reason"] == reason
    assert completion["signal_present"] is signal_present
    assert completion["provider_reason"] == provider_reason


# ---------------------------------------------------------------------------
# U1-U10, U16-U18: Ollama normalization
# ---------------------------------------------------------------------------


def test_u1_ollama_done_true_reason_absent():
    _assert_completion(
        normalize_ollama_completion(True, None),
        completed=True,
        reason="stop",
        signal_present=True,
        provider_reason=None,
    )


def test_u2_ollama_done_true_reason_stop():
    _assert_completion(
        normalize_ollama_completion(True, "stop"),
        completed=True,
        reason="stop",
        signal_present=True,
        provider_reason="stop",
    )


def test_u3_ollama_done_true_reason_length():
    _assert_completion(
        normalize_ollama_completion(True, "length"),
        completed=False,
        reason="length",
        signal_present=True,
        provider_reason="length",
    )


def test_u4_ollama_done_false_reason_absent():
    _assert_completion(
        normalize_ollama_completion(False, None),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason=None,
    )


def test_u5_ollama_done_false_reason_length():
    _assert_completion(
        normalize_ollama_completion(False, "length"),
        completed=False,
        reason="length",
        signal_present=True,
        provider_reason="length",
    )


def test_u6_ollama_inconsistent_done_false_reason_stop():
    _assert_completion(
        normalize_ollama_completion(False, "stop"),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason="stop",
    )


def test_u7_ollama_signal_absent():
    _assert_completion(
        normalize_ollama_completion(None, None),
        completed=False,
        reason="unknown",
        signal_present=False,
        provider_reason=None,
    )


def test_u8_ollama_done_true_unknown_reason():
    _assert_completion(
        normalize_ollama_completion(True, "foo"),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason="foo",
    )


def test_u9_ollama_unexpected_done_type():
    """U9 materializes a genuinely unexpected type.

    The earlier matrix listed done="true" here, which contradicts the explicit
    coercion rules (§2.2) and U22. The coercion rules win: "true" is a valid
    string representation (U22). U9 therefore uses a non-coercible value.
    """
    _assert_completion(
        normalize_ollama_completion(1.5, None),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason=None,
    )


def test_u10_u18_ollama_unexpected_done_reason_type():
    _assert_completion(
        normalize_ollama_completion(True, 123),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason="123",
    )


def test_u16_provider_reason_none_is_not_string_none():
    completion = normalize_ollama_completion(True, None)
    assert completion["provider_reason"] is None
    assert completion["provider_reason"] != "None"


def test_u17_ollama_inconsistent_completion_signal():
    _assert_completion(
        normalize_ollama_completion(False, "stop"),
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason="stop",
    )


# ---------------------------------------------------------------------------
# U11-U15: Groq normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "completed", "reason"),
    [
        ("stop", True, "stop"),
        ("length", False, "length"),
        ("content_filter", False, "content_filter"),
        ("foo", False, "unknown"),
    ],
)
def test_u11_u14_groq_finish_reason(raw, completed, reason):
    completion = normalize_groq_completion(raw)
    _assert_completion(
        completion,
        completed=completed,
        reason=reason,
        signal_present=True,
        provider_reason=raw,
    )


def test_u15_groq_signal_absent():
    _assert_completion(
        normalize_groq_completion(None),
        completed=False,
        reason="unknown",
        signal_present=False,
        provider_reason=None,
    )


# ---------------------------------------------------------------------------
# U20-U24: done coercion
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (True, True),
        (False, False),
        ("true", True),
        ("True", True),
        ("1", True),
        ("false", False),
        ("False", False),
        ("0", False),
        (1, True),
        (0, False),
        ("maybe", None),
        (1.5, None),
        (None, None),
        ([True], None),
    ],
)
def test_u20_u24_coerce_done(raw, expected):
    assert coerce_done(raw) is expected


@pytest.mark.parametrize(
    ("raw", "completed", "reason"),
    [
        (True, True, "stop"),
        (False, False, "unknown"),
        ("true", True, "stop"),
        ("false", False, "unknown"),
        (1, True, "stop"),
        (0, False, "unknown"),
        ("maybe", False, "unknown"),
    ],
)
def test_u22_u24_ollama_done_coercion_end_to_end(raw, completed, reason):
    _assert_completion(
        normalize_ollama_completion(raw, None),
        completed=completed,
        reason=reason,
        signal_present=True,
        provider_reason=None,
    )


def test_coerce_reason_aliases_and_unknown():
    assert coerce_reason("end_turn") == "stop"
    assert coerce_reason("max_tokens") == "length"
    assert coerce_reason("safety") == "content_filter"
    assert coerce_reason("LENGTH") == "length"
    assert coerce_reason("nonsense") == "unknown"
    assert coerce_reason(None) == "unknown"


def test_coerce_provider_reason_preserves_none():
    assert coerce_provider_reason(None) is None
    assert coerce_provider_reason("stop") == "stop"
    assert coerce_provider_reason(123) == "123"


# ---------------------------------------------------------------------------
# I1-I11: real adapters over mocked HTTP transports
# ---------------------------------------------------------------------------


def _ollama_payload(done=_MISSING, done_reason=_MISSING, content="Refined output"):
    payload = {
        "model": "test-model",
        "created_at": "2026-01-01T00:00:00Z",
        "message": {"role": "assistant", "content": content},
        "prompt_eval_count": 10,
        "eval_count": 5,
    }
    if done is not _MISSING:
        payload["done"] = done
    if done_reason is not _MISSING:
        payload["done_reason"] = done_reason
    return payload


def _ollama_arch(handler, timeout=5.0):
    arch = OllamaArchitect(
        model_name="test-model", host="http://test", timeout=timeout
    )
    arch._client = ollama.AsyncClient(
        host="http://test", transport=httpx.MockTransport(handler)
    )
    return arch


def _ok_ollama(payload):
    async def handler(request):
        return httpx.Response(200, json=payload)

    return handler


@pytest.mark.asyncio
async def test_i1_ollama_http_done_stop():
    arch = _ollama_arch(_ok_ollama(_ollama_payload(True, "stop")))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=True,
        reason="stop",
        signal_present=True,
        provider_reason="stop",
    )


@pytest.mark.asyncio
async def test_i2_ollama_http_done_length():
    arch = _ollama_arch(_ok_ollama(_ollama_payload(True, "length")))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=False,
        reason="length",
        signal_present=True,
        provider_reason="length",
    )


@pytest.mark.asyncio
async def test_i3_ollama_http_missing_done():
    arch = _ollama_arch(_ok_ollama(_ollama_payload()))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=False,
        reason="unknown",
        signal_present=False,
        provider_reason=None,
    )


@pytest.mark.asyncio
async def test_i4_ollama_http_inconsistent_signal():
    arch = _ollama_arch(_ok_ollama(_ollama_payload(False, "stop")))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=False,
        reason="unknown",
        signal_present=True,
        provider_reason="stop",
    )


@pytest.mark.asyncio
async def test_i5_ollama_http_unexpected_done_type():
    """The SDK rejects the raw type while parsing → fail-closed ProviderError."""
    arch = _ollama_arch(_ok_ollama(_ollama_payload("maybe", None)))
    with pytest.raises(ProviderError):
        await arch.generate("hello")


@pytest.mark.asyncio
async def test_i10_ollama_http_timeout():
    async def slow(request):
        await asyncio.sleep(0.2)
        return httpx.Response(200, json=_ollama_payload(True, "stop"))

    arch = _ollama_arch(slow, timeout=0.05)
    with pytest.raises(ProviderTimeout):
        await arch.generate("hello")


@pytest.mark.asyncio
async def test_i11_ollama_http_provider_error():
    async def failing(request):
        return httpx.Response(500, json={"error": "boom"})

    arch = _ollama_arch(failing)
    with pytest.raises(ProviderError):
        await arch.generate("hello")


def _groq_payload(finish_reason=_MISSING, choices=_MISSING):
    choice = {
        "index": 0,
        "message": {"role": "assistant", "content": "Refined output"},
        "logprobs": None,
    }
    if finish_reason is not _MISSING:
        choice["finish_reason"] = finish_reason
    payload = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1700000000,
        "model": "test-model",
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    if choices is _MISSING:
        payload["choices"] = [choice]
    else:
        payload["choices"] = choices
    return payload


def _groq_arch(handler):
    arch = GroqArchitect(model_name="test-model", api_key="test-key")
    arch.client = AsyncGroq(
        api_key="test-key",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return arch


def _ok_groq(payload):
    async def handler(request):
        return httpx.Response(200, json=payload)

    return handler


@pytest.mark.asyncio
async def test_i6_groq_http_finish_stop():
    arch = _groq_arch(_ok_groq(_groq_payload("stop")))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=True,
        reason="stop",
        signal_present=True,
        provider_reason="stop",
    )


@pytest.mark.asyncio
async def test_i7_groq_http_finish_length():
    arch = _groq_arch(_ok_groq(_groq_payload("length")))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=False,
        reason="length",
        signal_present=True,
        provider_reason="length",
    )


@pytest.mark.asyncio
async def test_i8_groq_http_missing_finish_reason():
    arch = _groq_arch(_ok_groq(_groq_payload()))
    result = await arch.generate("hello")
    _assert_completion(
        result["completion"],
        completed=False,
        reason="unknown",
        signal_present=False,
        provider_reason=None,
    )


@pytest.mark.asyncio
async def test_i9_u19_groq_http_empty_choices():
    arch = _groq_arch(_ok_groq(_groq_payload(choices=[])))
    with pytest.raises(ProviderError):
        await arch.generate("hello")
