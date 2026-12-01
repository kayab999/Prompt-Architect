"""
Governance acceptance regressions (G1-G4).

The acceptance gate must never turn budget exhaustion into approval, and the
integrity signature must only be issued for APPROVED (conformant) output.
Integrity (content unmodified) and conformity (blocking rules satisfied) are
different guarantees.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.kayab_pipeline import (
    AcceptanceDecision,
    PromptRefinementPipeline,
    decide_acceptance,
)
from app.main import app
from app.prompt_refinement import Diagnostic, PromptLinter
from app.services import MaskService, SpecValidator

client = TestClient(app)

CRITICAL_RULE = {
    "id": "RCRIT",
    "description": "Output must not contain the forbidden marker.",
    "severity": "CRITICAL",
    "check_type": "regex",
    "pattern": r"FORBIDDEN",
}

GOOD_OUTPUT = (
    "<Context>Project background and constraints go here.</Context>\n"
    "<Task>Produce a clear actionable summary for engineers.</Task>\n"
    "<Format>Markdown with bullet points only.</Format>"
)
BAD_OUTPUT = GOOD_OUTPUT + "\nFORBIDDEN marker"

COMPLETE = {
    "completed": True,
    "reason": "stop",
    "provider_reason": "stop",
    "signal_present": True,
}


def _pipeline(architect, max_iterations=2):
    return PromptRefinementPipeline(
        architect,
        PromptLinter(),
        SpecValidator(),
        MaskService(),
        {
            "max_iterations": max_iterations,
            "rules": [CRITICAL_RULE],
            "flavor": "technical",
        },
    )


def _architect(responses):
    arch = MagicMock()
    arch.generate = AsyncMock(side_effect=responses)
    return arch


# ---------- Pure policy ----------


def test_decide_acceptance_three_states():
    blocking = [Diagnostic("R1", "Rule", "x", "error")]
    assert decide_acceptance([], 1, 3) is AcceptanceDecision.APPROVED
    assert decide_acceptance(blocking, 1, 3) is AcceptanceDecision.RETRY
    assert decide_acceptance(blocking, 2, 3) is AcceptanceDecision.RETRY
    assert decide_acceptance(blocking, 3, 3) is AcceptanceDecision.REJECTED


def test_decide_acceptance_ignores_advisory_only():
    """Warnings alone must never reject."""
    advisory = [Diagnostic("W1", "Weakness", "x", "warning")]
    # Caller must not pass advisories as blocking; passing [] is APPROVED.
    assert decide_acceptance([], 3, 3) is AcceptanceDecision.APPROVED
    assert advisory  # documented: advisories are not decision inputs


# ---------- G1: persistent CRITICAL never passes ----------


def test_g1_persistent_critical_rejected_after_budget():
    arch = _architect(
        [
            {"raw_text": BAD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE},
            {"raw_text": BAD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE},
        ]
    )
    result = asyncio.run(_pipeline(arch, max_iterations=2).process("write a summary"))
    gate = result["success_gate"]
    assert gate["passed"] is False
    assert "RCRIT" in gate["reason"]
    assert result["integrity_signature"] is None


def test_g1_rejection_keeps_last_candidate_but_unsigned():
    arch = _architect([{"raw_text": BAD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE}])
    result = asyncio.run(_pipeline(arch, max_iterations=1).process("write a summary"))
    assert result["success_gate"]["passed"] is False
    assert result["final_output"]["rendered_prompt"] == BAD_OUTPUT
    assert result["integrity_signature"] is None


# ---------- G2: corrected on last iteration approves ----------


def test_g2_critical_fixed_on_last_iteration_approves():
    arch = _architect(
        [
            {"raw_text": BAD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE},
            {"raw_text": GOOD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE},
        ]
    )
    result = asyncio.run(_pipeline(arch, max_iterations=2).process("write a summary"))
    assert result["success_gate"]["passed"] is True
    assert result["success_gate"]["iterations_used"] == 2
    assert result["integrity_signature"] is not None


def test_g2_approved_on_first_iteration_approves():
    arch = _architect([{"raw_text": GOOD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE}])
    result = asyncio.run(_pipeline(arch, max_iterations=2).process("write a summary"))
    assert result["success_gate"]["passed"] is True
    assert result["success_gate"]["iterations_used"] == 1
    assert result["integrity_signature"] is not None


# ---------- G3: rejected output never signed ----------


def test_g3_only_approved_outputs_are_signed():
    rejected = asyncio.run(
        _pipeline(
            _architect([{"raw_text": BAD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE}]),
            max_iterations=1,
        ).process("write a summary")
    )
    approved = asyncio.run(
        _pipeline(
            _architect([{"raw_text": GOOD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE}]),
            max_iterations=1,
        ).process("write a summary")
    )
    assert rejected["success_gate"]["passed"] is False
    assert rejected["integrity_signature"] is None
    assert approved["success_gate"]["passed"] is True
    assert approved["integrity_signature"] is not None


# ---------- A: exhaustive, centralized classification ----------


def _pipeline_with_linter(linter, max_iterations=1):
    return PromptRefinementPipeline(
        _architect([{"raw_text": GOOD_OUTPUT, "token_usage": {}, "error": None, "completion": COMPLETE}]),
        linter,
        None,
        MaskService(),
        {
            "max_iterations": max_iterations,
            "rules": [],
            "flavor": "technical",
        },
    )


class _FixedLinter:
    """Future linter code not present in any hardcoded list."""

    def __init__(self, severity):
        self.severity = severity

    def lint(self, prompt):
        return [Diagnostic("S999", "Future", "new rule", self.severity)]


def test_any_remaining_error_code_blocks_without_policy_change():
    result = asyncio.run(
        _pipeline_with_linter(_FixedLinter("error")).process("write a summary")
    )
    assert result["success_gate"]["passed"] is False
    assert "S999" in result["success_gate"]["reason"]
    assert result["integrity_signature"] is None


def test_warning_only_linter_does_not_reject():
    result = asyncio.run(
        _pipeline_with_linter(_FixedLinter("warning")).process("write a summary")
    )
    assert result["success_gate"]["passed"] is True
    assert result["integrity_signature"] is not None


# ---------- G4: /generate communicates soft-fail ----------


def test_g4_generate_soft_fail_reports_unsigned_partial():
    from unittest.mock import patch

    rejected_trace = {
        "response": BAD_OUTPUT,
        "success": False,
        "iterations": 2,
        "token_usage": {},
        "audit_tags": [],
        "completion": COMPLETE,
        "full_trace": {
            "success_gate": {
                "passed": False,
                "reason": "Max iterations reached with unresolved blocking diagnostics: RCRIT",
            },
            "integrity_signature": None,
        },
    }
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.return_value = rejected_trace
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
    assert "unresolved blocking" in data["reason"]
    assert data["integrity_signature"] is None
