"""Central acceptance policy tests (point A of the final review)."""

import pytest

from app.policy import (
    BLOCKING_DIAGNOSTIC_SEVERITIES,
    BLOCKING_RULE_SEVERITIES,
    is_blocking_severity,
    rule_diagnostic_severity,
)


@pytest.mark.parametrize("severity", ["error", "critical", "ERROR", "Critical", " error "])
def test_error_severities_block(severity):
    assert is_blocking_severity(severity) is True


@pytest.mark.parametrize("severity", ["warning", "info", "", None, "advisory"])
def test_non_error_severities_do_not_block(severity):
    assert is_blocking_severity(severity) is False


@pytest.mark.parametrize("severity", ["CRITICAL", "critical", " Critical "])
def test_critical_rules_block(severity):
    assert rule_diagnostic_severity(severity) == "error"


@pytest.mark.parametrize("severity", ["HIGH", "MEDIUM", "LOW", "", None])
def test_non_critical_rules_are_advisory(severity):
    assert rule_diagnostic_severity(severity) == "warning"


def test_policy_sets_are_explicit():
    assert BLOCKING_DIAGNOSTIC_SEVERITIES == {"error", "critical"}
    assert BLOCKING_RULE_SEVERITIES == {"CRITICAL"}
