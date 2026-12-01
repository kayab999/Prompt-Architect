"""Central acceptance policy.

Single source of truth for which diagnostics block approval. Keeping the
classification here (instead of per-module code lists) means a new linter code
or governance rule cannot silently become non-blocking.

Rules:
  - Any diagnostic whose severity is "error" (or "critical") blocks.
  - Only governance rules with severity CRITICAL block; the rest are advisory.
  - Warnings/info never block.
"""

BLOCKING_DIAGNOSTIC_SEVERITIES = frozenset({"error", "critical"})
BLOCKING_RULE_SEVERITIES = frozenset({"CRITICAL"})


def is_blocking_severity(severity: str) -> bool:
    """True iff a diagnostic with this severity must block acceptance."""
    return str(severity or "").strip().lower() in BLOCKING_DIAGNOSTIC_SEVERITIES


def rule_diagnostic_severity(rule_severity: str) -> str:
    """Map a governance rule severity to a diagnostic severity.

    CRITICAL rules produce blocking diagnostics; every other rule severity is
    advisory guidance for the next iteration.
    """
    if str(rule_severity or "").strip().upper() in BLOCKING_RULE_SEVERITIES:
        return "error"
    return "warning"
