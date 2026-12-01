from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime, timezone
from enum import Enum


class RuleSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RuleResult(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class ControlLogEntry(BaseModel):
    rule_id: str
    rule_result: RuleResult
    rule_severity: RuleSeverity
    iteration: int
    action_taken: str
    details: str
    timestamp: datetime
    source: str = "system"
    flavor: str = "unknown"


class CognitiveTraceEntry(BaseModel):
    iteration: int
    architect_draft: Dict[str, Any]
    linter_feedback: Dict[str, Any]
    spec_feedback: Dict[str, Any]
    model_id: str
    confidence: float
    token_usage: Dict[str, Any]
    timestamp: datetime



# Hard cap on user-provided prompt text (chars). Local-only endpoint, but an
# unbounded input can still cause disproportionate RAM use, processing time
# and provider errors. ~100k chars is far above normal prompt sizes.
USER_INPUT_MAX_LENGTH = 100_000


def _require_non_blank(value: str) -> str:
    """Reject empty/whitespace-only input at the API boundary (422, not 500)."""
    if not value or not value.strip():
        raise ValueError("Input must not be empty or whitespace-only")
    return value


class ProfileInfo(BaseModel):
    key: str
    name: str
    description: str


class GenerateRequest(BaseModel):
    user_input: str = Field(
        ...,
        max_length=USER_INPUT_MAX_LENGTH,
        description="The user's draft prompt (max {n} chars)".format(
            n=USER_INPUT_MAX_LENGTH
        ),
    )
    profile_key: str
    # Allow specifying a model to override the default
    model: str = "deepseek-r1:1.5b"

    _validate_user_input = field_validator("user_input")(_require_non_blank)


# Authorized completion reasons. Anything outside this set is normalized to
# "unknown" by the provider adapters (fail-closed).
CompletionReason = Literal[
    "stop", "length", "content_filter", "timeout", "error", "unknown"
]


class CompletionInfo(BaseModel):
    """
    Provider completion signal, normalized to a strict contract.

    `completed` is True only when the provider explicitly signalled a clean
    stop. Missing, unknown or inconsistent signals are fail-closed: the
    pipeline must never sign a generation it cannot prove complete.
    """

    completed: bool
    reason: CompletionReason
    # Original provider value, coerced to str. None is preserved (never "None").
    provider_reason: Optional[str] = None
    # True when the provider response carried any raw completion field, even
    # if its value was invalid (computed before normalization).
    signal_present: bool


class GenerateResponse(BaseModel):
    response: str
    success: bool = True
    reason: Optional[str] = None
    iterations: int = 0
    integrity_signature: Optional[Dict[str, Any]] = None
    # Mandatory on functional HTTP 200 responses (success and soft-fail).
    # Transport errors keep their own 504/502/500 schemas.
    completion: CompletionInfo


class StatusResponse(BaseModel):
    operational_tier_id: int
    operational_tier_name: str
    hardware_info: Dict[str, Any]


class Signature(BaseModel):
    """
    DSPy-style Signature definition for prompts.
    Defines the contract for input/output/constraints.
    """

    input_variables: List[str] = Field(
        default_factory=list,
        description="List of expected input variable names (e.g. ['question', 'context'])",
    )
    output_format: str = Field(
        default="text",
        description="Expected output format (e.g. 'json', 'text', 'markdown')",
    )
    constraints: List[str] = Field(
        default_factory=list,
        description="List of constraints (e.g. 'No verbose explanations', 'JSON only')",
    )


class PromptMetadata(BaseModel):
    """
    Schema for validating the JSON 'metadata' field in the database.
    Ensures safe persistence of nested fields.
    """

    model_specifics: Dict[str, Any] = Field(default_factory=dict)
    variables: List[str] = Field(default_factory=list)
    guidelines: str = ""
    timestamp: str = ""
    signature: Optional[Signature] = Field(default_factory=Signature)

    @field_validator("signature", mode="before")
    @classmethod
    def validate_signature(cls, v):
        if v is None:
            return Signature()
        if isinstance(v, dict):
            return Signature(**v)
        return v


class LibraryEntry(BaseModel):
    category: str = "General"
    model_specifics: Dict[str, Any] = {}
    template: str
    variables: List[str] = []
    guidelines: str = ""
    prompt: str
    version: int
    timestamp: str
    # New DSPy Signature field
    signature: Optional[Signature] = Field(
        default_factory=Signature,
        description="DSPy-style signature defining input/output contract",
    )

    @field_validator("signature", mode="before")
    @classmethod
    def validate_signature(cls, v):
        if v is None:
            return Signature()
        if isinstance(v, dict):
            return Signature(**v)
        return v


class EpisodicMemory(BaseModel):
    """
    Represents a discrete event in KAYAB's execution history.
    Strictly validated to ensure memory integrity.
    """

    prompt_name: str = Field(..., description="The name of the prompt template used")
    input_data: str = Field(..., description="The raw input fed to the task")
    output_data: str = Field(..., description="The raw output generated by the model")

    # Cognitive Context
    entropy_at_execution: float = Field(
        ..., ge=0.0, le=1.0, description="System entropy (0-1) at start of task"
    )
    pid_output: float = Field(..., description="Control signal from PID controller")
    execution_time_ms: float = Field(
        ..., ge=0.0, description="Total execution latency in milliseconds"
    )

    # Metadata
    model_used: Optional[str] = Field(
        None, description="The specific model ID that performed inference"
    )
    timestamp: Optional[datetime] = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class SystemState(BaseModel):
    """
    Represents a full snapshot of the Control System state for rollback purposes.
    """

    snapshot_tag: str
    kp: float
    ki: float
    kd: float
    integral_term: float
    last_error: float
    primary_model: str
    fallback_model: str
    is_stable: bool = True
    timestamp: Optional[datetime] = None


class AutoOptimizeRequest(BaseModel):
    prompt: str
    refiner_model: str
    target_model: str
    loops: int = 3


class OptimizeRequest(BaseModel):
    prompt: str = Field(..., max_length=USER_INPUT_MAX_LENGTH)
    intent: str = Field(..., max_length=USER_INPUT_MAX_LENGTH)
    target_model: str
    refiner_model: str

    _validate_prompt = field_validator("prompt")(_require_non_blank)


class OptimizeResponse(BaseModel):
    optimized_prompt: str
    model_profile_used: str
    operational_tier: str


class GroqKeyRequest(BaseModel):
    # Full Groq API key. Never logged, never echoed back in responses.
    api_key: str = Field(..., min_length=1, max_length=256)


class GroqKeyStatusResponse(BaseModel):
    groq_configured: bool
    source: str  # "env" | "backend" (from where the key originates)


class VerifyRequest(BaseModel):
    text: str = Field(..., max_length=USER_INPUT_MAX_LENGTH * 2)
    integrity_signature: Dict[str, Any]


class VerifyResponse(BaseModel):
    verified: bool
    detail: str


class TestRequest(BaseModel):
    refined_prompt: str
    target_model: str


class RefineLoopRequest(BaseModel):
    user_input: str = Field(
        ...,
        max_length=USER_INPUT_MAX_LENGTH,
        description="La instrucción original del usuario",
    )
    flavor: str = Field(
        default="technical",
        description="El perfil de refinamiento: 'technical' o 'creative'",
    )
    context_id: Optional[str] = None
    # Keep these for backward compatibility during transition if needed
    refiner_model: Optional[str] = "deepseek-r1:1.5b"
    max_iterations: int = 3

    _validate_user_input = field_validator("user_input")(_require_non_blank)


class RefineLoopResponse(BaseModel):
    id: str
    final_prompt: str
    iterations: int
    history: List[Dict[str, Any]]
    success: bool
    success_gate: Optional[Dict[str, Any]] = None
    integrity_signature: Optional[Dict[str, Any]] = None


class VisualPromptRequest(BaseModel):
    subject: str
    text_content: str = ""
    environment: str = ""
    lighting: str = ""
    camera: str = ""
    render_style: str = ""
    model_id: str = "nano-banana-pro"
