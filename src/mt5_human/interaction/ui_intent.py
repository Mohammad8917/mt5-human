"""Typed, non-executing contract for narrowly scoped MT5 chart intents.

This module defines intent, target identity, cancellation, and audit contracts only.
It deliberately contains no mouse/keyboard executor and performs no desktop input.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import PureWindowsPath
from threading import Event

from mt5_human.contracts.time import normalize_utc


class UIAction(StrEnum):
    """Chart actions covered by the first visual-interaction contract."""

    SWITCH_TIMEFRAME = "switch_timeframe"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"


class IntentPrecondition(StrEnum):
    """Conditions that must be freshly verified before an action is considered."""

    TARGET_IDENTITY_VERIFIED = "target_identity_verified"
    TARGET_IS_FOREGROUND = "target_is_foreground"
    EXPECTED_CHART_STATE_VERIFIED = "expected_chart_state_verified"
    NO_MANUAL_INTERACTION_PENDING = "no_manual_interaction_pending"
    HUMAN_CONFIRMATION_GRANTED = "human_confirmation_granted"


class IntentPostcondition(StrEnum):
    """Observable conditions required before an action may be reported successful."""

    TARGET_IDENTITY_UNCHANGED = "target_identity_unchanged"
    SYMBOL_UNCHANGED = "symbol_unchanged"
    TIMEFRAME_MATCHES_EXPECTATION = "timeframe_matches_expectation"
    FRESH_SCREENSHOT_CAPTURED = "fresh_screenshot_captured"
    EVIDENCE_HASH_VERIFIED = "evidence_hash_verified"
    AUDIT_EVENT_RECORDED = "audit_event_recorded"


class AuditDecision(StrEnum):
    """Auditable decision/result categories for a future bounded executor."""

    AUTHORIZED = "authorized"
    DENIED = "denied"
    CANCELLED = "cancelled"
    FAILED = "failed"
    COMPLETED = "completed"


@dataclass(frozen=True)
class WindowTarget:
    """Exact native MT5 window/process identity expected by an intent."""

    window_handle: int
    process_id: int
    executable_path: str
    title: str

    def __post_init__(self) -> None:
        """Reject incomplete or unverifiable target identities."""
        for name, value in (
            ("window_handle", self.window_handle),
            ("process_id", self.process_id),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be a positive integer")
            if value <= 0:
                raise ValueError(f"{name} must be a positive integer")

        if (
            not isinstance(self.executable_path, str)
            or not self.executable_path.strip()
        ):
            raise ValueError(
                "executable_path must be a non-empty absolute Windows path"
            )
        executable = PureWindowsPath(self.executable_path)
        if not executable.is_absolute():
            raise ValueError("executable_path must be an absolute Windows path")
        if executable.name.casefold() != "terminal64.exe":
            raise ValueError("executable_path must identify terminal64.exe")

        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title must be a non-empty string")
        if self.title != self.title.strip():
            raise ValueError("title must not contain surrounding whitespace")


@dataclass(frozen=True)
class ChartState:
    """Symbol/timeframe pair independently observed from the visible chart."""

    symbol: str
    timeframe: str

    def __post_init__(self) -> None:
        """Require explicit, unambiguous chart labels."""
        for name, value in (("symbol", self.symbol), ("timeframe", self.timeframe)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            if value != value.strip():
                raise ValueError(f"{name} must not contain surrounding whitespace")


@dataclass(frozen=True)
class UIIntent:
    """Immutable proposal for one bounded, human-confirmed chart action.

    Creating or validating an intent does not authorize or execute desktop input.
    """

    intent_id: str
    action: UIAction
    target: WindowTarget
    expected_chart: ChartState
    reason: str
    requested_timeframe: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    human_confirmation_required: bool = True

    def __post_init__(self) -> None:
        """Validate action-specific fields and retain a fail-closed contract."""
        if not isinstance(self.intent_id, str) or not self.intent_id.strip():
            raise ValueError("intent_id must be a non-empty string")
        if self.intent_id != self.intent_id.strip():
            raise ValueError("intent_id must not contain surrounding whitespace")
        if not isinstance(self.action, UIAction):
            raise TypeError("action must be a UIAction")
        if not isinstance(self.intent_id, str) or not self.intent_id.strip():
            raise ValueError("intent_id must be a non-empty string")
        if self.intent_id != self.intent_id.strip():
            raise ValueError("intent_id must not contain surrounding whitespace")
        if not isinstance(self.action, UIAction):
            raise TypeError("action must be a UIAction")
        if not isinstance(self.target, WindowTarget):
            raise TypeError("target must be a WindowTarget")
        if not isinstance(self.expected_chart, ChartState):
            raise TypeError("expected_chart must be a ChartState")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must be a non-empty string")
        if self.reason != self.reason.strip():
            raise ValueError("reason must not contain surrounding whitespace")
        if not isinstance(self.created_at, datetime):
            raise TypeError("created_at must be a datetime")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        object.__setattr__(self, "created_at", normalize_utc(self.created_at))
        if self.human_confirmation_required is not True:
            raise ValueError("human confirmation must remain required")

        if self.action is UIAction.SWITCH_TIMEFRAME:
            if (
                not isinstance(self.requested_timeframe, str)
                or not self.requested_timeframe.strip()
            ):
                raise ValueError(
                    "requested_timeframe is required for switch_timeframe"
                )
            if self.requested_timeframe != self.requested_timeframe.strip():
                raise ValueError(
                    "requested_timeframe must not contain surrounding whitespace"
                )
            if self.requested_timeframe == self.expected_chart.timeframe:
                raise ValueError(
                    "requested_timeframe must differ from the observed timeframe"
                )
        elif self.requested_timeframe is not None:
            raise ValueError(
                "requested_timeframe is only valid for switch_timeframe"
            )

    @property
    def expected_result_chart(self) -> ChartState:
        """Return the exact symbol/timeframe pair that must be observed afterward."""
        return ChartState(
            symbol=self.expected_chart.symbol,
            timeframe=(
                self.requested_timeframe
                if self.requested_timeframe is not None
                else self.expected_chart.timeframe
            ),
        )

    @property
    def required_preconditions(self) -> tuple[IntentPrecondition, ...]:
        """Return the mandatory checks; no precondition is implicitly satisfied."""
        return (
            IntentPrecondition.TARGET_IDENTITY_VERIFIED,
            IntentPrecondition.TARGET_IS_FOREGROUND,
            IntentPrecondition.EXPECTED_CHART_STATE_VERIFIED,
            IntentPrecondition.NO_MANUAL_INTERACTION_PENDING,
            IntentPrecondition.HUMAN_CONFIRMATION_GRANTED,
        )

    @property
    def required_postconditions(self) -> tuple[IntentPostcondition, ...]:
        """Return the evidence checks required before success can be reported."""
        return (
            IntentPostcondition.TARGET_IDENTITY_UNCHANGED,
            IntentPostcondition.SYMBOL_UNCHANGED,
            IntentPostcondition.TIMEFRAME_MATCHES_EXPECTATION,
            IntentPostcondition.FRESH_SCREENSHOT_CAPTURED,
            IntentPostcondition.EVIDENCE_HASH_VERIFIED,
            IntentPostcondition.AUDIT_EVENT_RECORDED,
        )


class IntentCancelledError(RuntimeError):
    """Raised when a pending visual interaction is cancelled."""


class CancellationToken:
    """Thread-safe cancellation signal for a future bounded interaction."""

    def __init__(self) -> None:
        self._event = Event()

    def cancel(self) -> None:
        """Request cancellation; the consumer must stop before another action."""
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        """Return whether cancellation has been requested."""
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        """Fail closed when cancellation has been requested."""
        if self.is_cancelled:
            raise IntentCancelledError("Visual interaction was cancelled")


@dataclass(frozen=True)
class CompletionEvidenceReference:
    """Immutable metadata reference associated with a completed intent.

    This value does not read a screenshot, calculate its digest, or independently
    verify the target process. Those checks belong to a future evidence verifier.
    """

    intent_id: str
    action: UIAction
    target: WindowTarget
    expected_chart: ChartState
    observed_chart: ChartState
    screenshot_reference: str
    screenshot_sha256: str
    captured_at: datetime

    def __post_init__(self) -> None:
        """Validate evidence metadata without claiming to verify external bytes."""
        if not isinstance(self.target, WindowTarget):
            raise TypeError("target must be a WindowTarget")
        if not isinstance(self.expected_chart, ChartState):
            raise TypeError("expected_chart must be a ChartState")
        if not isinstance(self.observed_chart, ChartState):
            raise TypeError("observed_chart must be a ChartState")
        if self.observed_chart != self.expected_chart:
            raise ValueError("observed_chart must match expected_chart")
        if (
            not isinstance(self.screenshot_reference, str)
            or not self.screenshot_reference.strip()
        ):
            raise ValueError("screenshot_reference must be a non-empty string")
        if self.screenshot_reference != self.screenshot_reference.strip():
            raise ValueError(
                "screenshot_reference must not contain surrounding whitespace"
            )
        if (
            not isinstance(self.screenshot_sha256, str)
            or len(self.screenshot_sha256) != 64
            or any(
                character not in "0123456789abcdefABCDEF"
                for character in self.screenshot_sha256
            )
        ):
            raise ValueError(
                "screenshot_sha256 must be a 64-character hexadecimal digest"
            )
        if not isinstance(self.captured_at, datetime):
            raise TypeError("captured_at must be a datetime")
        if self.captured_at.tzinfo is None or self.captured_at.utcoffset() is None:
            raise ValueError("captured_at must be timezone-aware")
        object.__setattr__(self, "captured_at", normalize_utc(self.captured_at))


@dataclass(frozen=True)
class IntentAuditEvent:
    """Immutable audit record; authorization is explicitly distinct from execution."""

    intent_id: str
    action: UIAction
    decision: AuditDecision
    target: WindowTarget
    reason: str
    execution_performed: bool = False
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completion_evidence: CompletionEvidenceReference | None = None

    def __post_init__(self) -> None:
        """Reject inconsistent or incomplete audit records."""
        if not isinstance(self.intent_id, str) or not self.intent_id.strip():
            raise ValueError("intent_id must be a non-empty string")
        if not isinstance(self.action, UIAction):
            raise TypeError("action must be a UIAction")
        if not isinstance(self.decision, AuditDecision):
            raise TypeError("decision must be an AuditDecision")
        if not isinstance(self.target, WindowTarget):
            raise TypeError("target must be a WindowTarget")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must be a non-empty string")
        if self.intent_id != self.intent_id.strip():
            raise ValueError("intent_id must not contain surrounding whitespace")
        if self.reason != self.reason.strip():
            raise ValueError("reason must not contain surrounding whitespace")
        if not isinstance(self.execution_performed, bool):
            raise TypeError("execution_performed must be a boolean")
        if self.completion_evidence is not None and not isinstance(
            self.completion_evidence, CompletionEvidenceReference
        ):
            raise TypeError(
                "completion_evidence must be a CompletionEvidenceReference"
            )
        if self.completion_evidence is not None:
            if self.decision is not AuditDecision.COMPLETED:
                raise ValueError(
                    "completion evidence is only valid for completed events"
                )
            if self.completion_evidence.intent_id != self.intent_id:
                raise ValueError(
                    "completion evidence intent_id must match audit intent_id"
                )
            if self.completion_evidence.action is not self.action:
                raise ValueError(
                    "completion evidence action must match audit action"
                )
            if self.completion_evidence.target != self.target:
                raise ValueError(
                    "completion evidence target must match audit target"
                )
        if not isinstance(self.occurred_at, datetime):
            raise TypeError("occurred_at must be a datetime")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        object.__setattr__(self, "occurred_at", normalize_utc(self.occurred_at))
        if self.decision is AuditDecision.COMPLETED:
            if not self.execution_performed:
                raise ValueError(
                    "completed audit events require execution_performed=True"
                )
            if self.completion_evidence is None:
                raise ValueError("completed audit events require completion_evidence")
        if self.decision in {
            AuditDecision.AUTHORIZED,
            AuditDecision.DENIED,
            AuditDecision.CANCELLED,
        } and self.execution_performed:
            raise ValueError(
                f"{self.decision.value} audit events must not claim execution"
            )
