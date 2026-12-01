"""Contract tests for prompt pipeline (architect mocked only)."""

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.kayab_pipeline import PromptRefinementPipeline
from app.main import app
from app.mcp_adapter import _build_architect, run_refinement
from app.ollama_architect import OllamaArchitect, _extract_models, _model_id_from_entry
from app.prompt_refinement import PromptLinter
from app.services import MaskService, SpecValidator

client = TestClient(app)

GOOD_OUTPUT = (
    "<Context>Project background and constraints go here.</Context>\n"
    "<Task>Produce a clear actionable summary for engineers.</Task>\n"
    "<Format>Markdown with bullet points only.</Format>"
)

COMPLETE = {
    "completed": True,
    "reason": "stop",
    "provider_reason": "stop",
    "signal_present": True,
}


def _incomplete(reason, provider_reason=None):
    return {
        "completed": False,
        "reason": reason,
        "provider_reason": provider_reason if provider_reason is not None else reason,
        "signal_present": True,
    }


def test_mask_sanitize_contract():
    mask = MaskService()
    result = mask.sanitize(
        {"raw_text": "<think>secret</think>Hello user@example.com"}
    )
    assert "secret" not in result["clean_text"]
    assert "[REDACTED_EMAIL]" in result["clean_text"]
    assert result["metadata"]["think_tags_removed"] == 1

def test_mask_strips_unclosed_think_block():
    """Truncated R1 output (num_predict cap mid-think) must not leak
    thinking content into the refined prompt."""
    mask = MaskService()
    result = mask.sanitize({"raw_text": "<think>secret reasoning never closed"})
    assert "secret" not in result["clean_text"]
    assert result["clean_text"] == ""
    assert result["metadata"]["think_tags_removed"] == 1

    # Paired + trailing unclosed mix
    mixed = mask.sanitize({"raw_text": "<think>a</think> answer <think>b"})
    assert mixed["clean_text"] == "answer"
    assert mixed["metadata"]["think_tags_removed"] == 2


def test_spec_get_default():
    validator = SpecValidator()
    spec = validator.get_spec()
    assert "required_fields" in spec
    result = validator.validate({"raw_text": "context task format"}, spec)
    assert result.schema_valid is True


def test_build_architect_ollama():
    arch = _build_architect("tinyllama:latest")
    assert isinstance(arch, OllamaArchitect)


def test_model_id_from_entry_variants():
    class Obj:
        model = "qwen3:8b"

    assert _model_id_from_entry(Obj()) == "qwen3:8b"
    assert _model_id_from_entry({"name": "llama3.2:latest"}) == "llama3.2:latest"
    assert _model_id_from_entry({"model": "x:latest"}) == "x:latest"


def test_extract_models_from_list_like():
    class Model:
        def __init__(self, model):
            self.model = model

    class Resp:
        models = [Model("a:latest"), Model("b:latest")]

    assert _extract_models(Resp()) == ["a:latest", "b:latest"]
    assert _extract_models({"models": [{"model": "c:1"}]}) == ["c:1"]


@pytest.mark.asyncio
async def test_run_refinement_with_mocked_architect(monkeypatch):
    mock_arch = MagicMock()
    mock_arch.generate = AsyncMock(
        return_value={
            "raw_text": (
                "<Context>Project background and constraints go here.</Context>\n"
                "<Task>Produce a clear actionable summary for engineers.</Task>\n"
                "<Format>Markdown with bullet points only.</Format>"
            ),
            "token_usage": {"prompt": 5, "completion": 15, "total": 20},
            "error": None,
            "completion": {
                "completed": True,
                "reason": "stop",
                "provider_reason": "stop",
                "signal_present": True,
            },
        }
    )

    monkeypatch.setattr(
        "app.mcp_adapter._build_architect", lambda *a, **k: mock_arch
    )

    result = await run_refinement(
        user_input="please write a short summary prompt",
        model="mock-model",
        flavor="technical",
        max_iterations=2,
    )

    assert result["success"] is True
    assert "Context" in result["response"] or "summary" in result["response"].lower()
    assert mock_arch.generate.called
    assert result["full_trace"]["success_gate"]["passed"] is True


def test_pipeline_empty_input():
    arch = MagicMock()
    arch.generate = AsyncMock()
    pipeline = PromptRefinementPipeline(
        arch, PromptLinter(), SpecValidator(), MaskService(), {"max_iterations": 1}
    )
    result = asyncio.run(pipeline.process(""))
    assert result["success_gate"]["passed"] is False
    assert not arch.generate.called


# ---------------------------------------------------------------------------
# P1-P13: completion gate through the pipeline and the HTTP contract
# ---------------------------------------------------------------------------


def _draft(text, completion, error=None):
    return {
        "raw_text": text,
        "token_usage": {"prompt": 5, "completion": 15, "total": 20},
        "error": error,
        "completion": completion,
    }


def _pipeline(architect, max_iterations=1):
    return PromptRefinementPipeline(
        architect,
        PromptLinter(),
        SpecValidator(),
        MaskService(),
        {"max_iterations": max_iterations, "flavor": "technical", "rules": []},
    )


def _architect(*drafts):
    arch = MagicMock()
    arch.generate = AsyncMock(side_effect=list(drafts))
    return arch


def test_p1_completed_generation_is_approved_and_signed():
    arch = _architect(_draft(GOOD_OUTPUT, COMPLETE))
    result = asyncio.run(_pipeline(arch).process("write a summary"))
    assert result["success_gate"]["passed"] is True
    assert result["integrity_signature"] is not None
    assert result["completion"].completed is True
    assert result["completion"].reason == "stop"


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("length", "length"),
        ("unknown", "unknown"),
        ("content_filter", "content_filter"),
    ],
)
def test_p2_p4_incomplete_generation_is_rejected_unsigned(reason, expected):
    arch = _architect(_draft(GOOD_OUTPUT, _incomplete(reason)))
    result = asyncio.run(_pipeline(arch).process("write a summary"))
    gate = result["success_gate"]
    assert gate["passed"] is False
    assert "Incomplete generation" in gate["reason"]
    assert f"finish reason: {expected}" in gate["reason"]
    assert result["integrity_signature"] is None
    assert result["completion"].completed is False
    assert result["completion"].reason == expected


def test_p5_deliberate_truncation_end_to_end():
    partial = "<Context>This prompt was cut off before the task"
    arch = _architect(_draft(partial, _incomplete("length")))
    result = asyncio.run(_pipeline(arch).process("write a long summary"))
    assert result["success_gate"]["passed"] is False
    assert result["integrity_signature"] is None
    # Sanitized partial candidate is preserved for diagnosis only.
    assert result["final_output"]["rendered_prompt"] == partial


def test_p6_transport_timeout_is_504_not_soft_fail():
    from app.errors import ProviderTimeout

    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = ProviderTimeout("ollama", "timed out")
        response = client.post(
            "/generate",
            json={
                "user_input": "write a summary",
                "profile_key": "technical",
                "model": "qwen2.5:0.5b",
            },
        )
    assert response.status_code == 504
    assert "completion" not in response.json()


def test_p7_provider_error_is_502_not_soft_fail():
    from app.errors import ProviderError

    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = ProviderError("groq", "empty choices in response")
        response = client.post(
            "/generate",
            json={
                "user_input": "write a summary",
                "profile_key": "technical",
                "model": "qwen2.5:0.5b",
            },
        )
    assert response.status_code == 502
    assert "completion" not in response.json()


def test_p8_normal_case_has_no_regression():
    arch = _architect(_draft(GOOD_OUTPUT, COMPLETE))
    result = asyncio.run(_pipeline(arch, max_iterations=3).process("write a summary"))
    assert result["success_gate"]["passed"] is True
    assert result["success_gate"]["iterations_used"] == 1
    assert result["integrity_signature"] is not None


def test_p9_completion_propagated_in_reject_and_fail():
    rejected = asyncio.run(
        _pipeline(_architect(_draft(GOOD_OUTPUT, _incomplete("length")))).process(
            "write a summary"
        )
    )
    assert rejected["completion"].completed is False
    assert rejected["completion"].reason == "length"

    failed = asyncio.run(
        _pipeline(
            _architect(_draft("", _incomplete("unknown"), error="boom"))
        ).process("write a summary")
    )
    assert failed["success_gate"]["passed"] is False
    assert failed["completion"] is not None
    assert failed["completion"].completed is False


def test_p10_completion_serialized_in_api_response():
    trace = {
        "response": GOOD_OUTPUT,
        "success": False,
        "iterations": 1,
        "token_usage": {},
        "audit_tags": [],
        "completion": _incomplete("length"),
        "full_trace": {
            "success_gate": {
                "passed": False,
                "reason": "Incomplete generation (finish reason: length)",
            },
            "integrity_signature": None,
        },
    }
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.return_value = trace
        response = client.post(
            "/generate",
            json={
                "user_input": "write a summary",
                "profile_key": "technical",
                "model": "qwen2.5:0.5b",
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is False
    assert data["completion"] == {
        "completed": False,
        "reason": "length",
        "provider_reason": "length",
        "signal_present": True,
    }


def test_p11_partial_text_never_presented_as_approved():
    partial = "<Context>Partial text with user@example.com"
    arch = _architect(_draft(partial, _incomplete("length")))
    result = asyncio.run(_pipeline(arch).process("write a summary"))
    assert result["success_gate"]["passed"] is False
    assert result["integrity_signature"] is None
    assert "user@example.com" not in result["final_output"]["rendered_prompt"]


def test_p12_verify_does_not_accept_rejected_output():
    from app.kayab_pipeline import verify_integrity_signature

    rejected_text = "<Context>truncated"
    assert verify_integrity_signature(None, rejected_text) is False

    response = client.post(
        "/verify", json={"text": rejected_text, "integrity_signature": {}}
    )
    assert response.status_code == 200
    assert response.json()["verified"] is False


def test_missing_completion_contract_is_internal_error():
    """A provider result without the completion contract is a 500, not an
    approval and not a functional rejection."""
    arch = _architect(
        {
            "raw_text": GOOD_OUTPUT,
            "token_usage": {},
            "error": None,
        }
    )
    with pytest.raises(RuntimeError, match="completion contract"):
        asyncio.run(_pipeline(arch).process("write a summary"))


class _TruncationProfile:
    """Minimal real profile: forces Ollama to stop on num_predict."""

    experimental = False
    use_system_role = True
    extra_system_directives = ""
    quirks = ()

    def ollama_options(self):
        return {"num_predict": 1, "temperature": 0.0}


def _pick_ollama_model(models):
    preferred = ("0.5b", "1.5b", "3b", "tiny", "small")
    for marker in preferred:
        for model in models:
            if marker in model.lower():
                return model
    return models[0]


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("PA_RUN_REAL_OLLAMA") != "1",
    reason="Real Ollama truncation test (set PA_RUN_REAL_OLLAMA=1 to run)",
)
async def test_p13_real_ollama_truncation():
    """Real truncation: Ollama + OllamaArchitect + pipeline, no mocks.

    Requires a running Ollama with at least one installed model. Run it before
    the release with PA_RUN_REAL_OLLAMA=1; the default suite stays hermetic.
    """
    import ollama

    try:
        listed = await ollama.AsyncClient(host=settings.OLLAMA_HOST).list()
    except Exception as exc:  # noqa: BLE001 - explicit skip with the cause
        pytest.skip(f"Ollama is not available: {exc}")

    models = _extract_models(listed)
    if not models:
        pytest.skip("No Ollama models installed")

    model = _pick_ollama_model(models)
    architect = OllamaArchitect(model_name=model, timeout=settings.OLLAMA_TIMEOUT)
    pipeline = PromptRefinementPipeline(
        architect,
        PromptLinter(),
        SpecValidator(),
        MaskService(),
        {
            "max_iterations": 1,
            "flavor": "technical",
            "rules": [],
            "model_profile": _TruncationProfile(),
        },
    )

    result = await pipeline.process(
        "Write at least 300 words about the history of the Roman Empire."
    )

    assert result["success_gate"]["passed"] is False
    assert result["integrity_signature"] is None
    assert "Incomplete generation" in result["success_gate"]["reason"]
    assert result["completion"].completed is False
    assert result["completion"].reason in ("length", "unknown")
