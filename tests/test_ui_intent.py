"""Offline tests for the typed, non-executing MT5 UI intent contract."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone

import pytest

from mt5_human.interaction.ui_intent import (
    AuditDecision,
    CancellationToken,
    ChartState,
    CompletionEvidenceReference,
    IntentAuditEvent,
    IntentCancelledError,
    IntentPostcondition,
    IntentPrecondition,
    UIAction,
    UIIntent,
    WindowTarget,
)


def make_target(**overrides: object) -> WindowTarget:
    values: dict[str, object] = {
        "window_handle": 1234,
        "process_id": 5678,
        "executable_path": r"C:\Program Files\MetaTrader 5\terminal64.exe",
        "title": "MetaTrader 5 - Demo",
    }
    values.update(overrides)
    return WindowTarget(**values)  # type: ignore[arg-type]


def make_intent(
    action: UIAction = UIAction.SWITCH_TIMEFRAME,
    **overrides: object,
) -> UIIntent:
    values: dict[str, object] = {
        "intent_id": "intent-001",
        "action": action,
        "target": make_target(),
        "expected_chart": ChartState("XAUUSD", "M5"),
        "reason": "Review the higher timeframe context",
        "requested_timeframe": (
            "H4" if action is UIAction.SWITCH_TIMEFRAME else None
        ),
        "created_at": datetime(2026, 12, 15, 12, 0, tzinfo=UTC),
        "human_confirmation_required": True,
    }
    values.update(overrides)
    return UIIntent(**values)  # type: ignore[arg-type]


def make_audit_event(
    decision: AuditDecision,
    *,
    execution_performed: bool = False,
) -> IntentAuditEvent:
    return IntentAuditEvent(
        intent_id="intent-001",
        action=UIAction.SWITCH_TIMEFRAME,
        decision=decision,
        target=make_target(),
        reason="Review the higher timeframe context",
        execution_performed=execution_performed,
    )


def make_completion_evidence(
    *,
    target: WindowTarget | None = None,
    expected_chart: ChartState | None = None,
    observed_chart: ChartState | None = None,
    screenshot_reference: str = "evidence/intent-001.png",
    screenshot_sha256: str = "a" * 64,
    captured_at: datetime | None = None,
) -> CompletionEvidenceReference:
    expected = expected_chart or ChartState("XAUUSD", "H4")
    return CompletionEvidenceReference(
        intent_id="intent-001",
        action=UIAction.SWITCH_TIMEFRAME,
        target=target or make_target(),
        expected_chart=expected,
        observed_chart=observed_chart or expected,
        screenshot_reference=screenshot_reference,
        screenshot_sha256=screenshot_sha256,
        captured_at=captured_at or datetime(2026, 12, 15, 12, 1, tzinfo=UTC),
    )


def test_window_target_requires_exact_native_identity() -> None:
    target = make_target()
    assert target.window_handle == 1234
    assert target.process_id == 5678
    assert target.executable_path.endswith("terminal64.exe")


@pytest.mark.parametrize("field", ["window_handle", "process_id"])
@pytest.mark.parametrize("value", [0, -1])
def test_window_target_rejects_non_positive_ids(field: str, value: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        make_target(**{field: value})


@pytest.mark.parametrize("field", ["window_handle", "process_id"])
def test_window_target_rejects_boolean_ids(field: str) -> None:
    with pytest.raises(TypeError, match="positive integer"):
        make_target(**{field: True})


@pytest.mark.parametrize(
    "path",
    [
        "terminal64.exe",
        r"C:\Program Files\MetaTrader 5\terminal.exe",
        "",
    ],
)
def test_window_target_rejects_unverifiable_executable_path(path: str) -> None:
    with pytest.raises(ValueError):
        make_target(executable_path=path)


def test_window_target_rejects_empty_or_padded_title() -> None:
    with pytest.raises(ValueError, match="title"):
        make_target(title="")
    with pytest.raises(ValueError, match="surrounding whitespace"):
        make_target(title=" MetaTrader 5 ")


@pytest.mark.parametrize(
    ("symbol", "timeframe"),
    [("", "M5"), ("XAUUSD", ""), (" XAUUSD", "M5"), ("XAUUSD", "M5 ")],
)
def test_chart_state_rejects_ambiguous_labels(
    symbol: str,
    timeframe: str,
) -> None:
    with pytest.raises(ValueError):
        ChartState(symbol, timeframe)


def test_timeframe_switch_intent_requires_explicit_target_timeframe() -> None:
    with pytest.raises(ValueError, match="requested_timeframe is required"):
        make_intent(requested_timeframe=None)


def test_timeframe_switch_intent_rejects_no_op_transition() -> None:
    with pytest.raises(ValueError, match="must differ"):
        make_intent(requested_timeframe="M5")


def test_timeframe_switch_intent_exposes_exact_expected_result() -> None:
    intent = make_intent()
    assert intent.expected_result_chart == ChartState("XAUUSD", "H4")


@pytest.mark.parametrize("action", [UIAction.ZOOM_IN, UIAction.ZOOM_OUT])
def test_zoom_intents_preserve_observed_chart_labels(action: UIAction) -> None:
    intent = make_intent(action)
    assert intent.requested_timeframe is None
    assert intent.expected_chart == ChartState("XAUUSD", "M5")
    assert intent.expected_result_chart == ChartState("XAUUSD", "M5")


def test_non_timeframe_intent_rejects_timeframe_target() -> None:
    with pytest.raises(ValueError, match="only valid"):
        make_intent(UIAction.ZOOM_IN, requested_timeframe="H1")


def test_intent_requires_human_confirmation() -> None:
    with pytest.raises(ValueError, match="human confirmation"):
        make_intent(human_confirmation_required=False)


def test_intent_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        make_intent(created_at=datetime(2026, 12, 15, 12, 0))


def test_intent_normalizes_aware_timestamp_to_utc() -> None:
    local_time = datetime(
        2026,
        12,
        15,
        14,
        0,
        tzinfo=timezone(timedelta(hours=2)),
    )
    assert make_intent(created_at=local_time).created_at == local_time.astimezone(UTC)


def test_intent_requires_reason_and_identifier() -> None:
    with pytest.raises(ValueError, match="intent_id"):
        make_intent(intent_id=" ")
    with pytest.raises(ValueError, match="reason"):
        make_intent(reason=" ")


def test_intent_is_immutable() -> None:
    intent = make_intent()
    with pytest.raises(FrozenInstanceError):
        intent.reason = "changed"  # type: ignore[misc]


def test_intent_exposes_all_mandatory_preconditions() -> None:
    assert make_intent().required_preconditions == (
        IntentPrecondition.TARGET_IDENTITY_VERIFIED,
        IntentPrecondition.TARGET_IS_FOREGROUND,
        IntentPrecondition.EXPECTED_CHART_STATE_VERIFIED,
        IntentPrecondition.NO_MANUAL_INTERACTION_PENDING,
        IntentPrecondition.HUMAN_CONFIRMATION_GRANTED,
    )


def test_intent_exposes_all_mandatory_postconditions() -> None:
    assert make_intent().required_postconditions == (
        IntentPostcondition.TARGET_IDENTITY_UNCHANGED,
        IntentPostcondition.SYMBOL_UNCHANGED,
        IntentPostcondition.TIMEFRAME_MATCHES_EXPECTATION,
        IntentPostcondition.FRESH_SCREENSHOT_CAPTURED,
        IntentPostcondition.EVIDENCE_HASH_VERIFIED,
        IntentPostcondition.AUDIT_EVENT_RECORDED,
    )


def test_cancellation_token_starts_active_and_can_be_cancelled() -> None:
    token = CancellationToken()
    assert not token.is_cancelled
    token.raise_if_cancelled()
    token.cancel()
    assert token.is_cancelled
    with pytest.raises(IntentCancelledError, match="cancelled"):
        token.raise_if_cancelled()


def test_authorization_audit_does_not_claim_execution() -> None:
    event = make_audit_event(AuditDecision.AUTHORIZED)
    assert event.execution_performed is False
    assert event.target == make_target()


def test_completed_audit_requires_execution_evidence() -> None:
    with pytest.raises(ValueError, match="execution_performed=True"):
        make_audit_event(AuditDecision.COMPLETED)


@pytest.mark.parametrize(
    "decision",
    [AuditDecision.AUTHORIZED, AuditDecision.DENIED, AuditDecision.CANCELLED],
)
def test_non_execution_audit_decisions_cannot_claim_execution(
    decision: AuditDecision,
) -> None:
    with pytest.raises(ValueError, match="must not claim execution"):
        make_audit_event(decision, execution_performed=True)


def test_audit_event_normalizes_aware_timestamp_to_utc() -> None:
    local_time = datetime(
        2026,
        12,
        15,
        14,
        0,
        tzinfo=timezone(timedelta(hours=2)),
    )
    event = IntentAuditEvent(
        intent_id="intent-001",
        action=UIAction.ZOOM_IN,
        decision=AuditDecision.AUTHORIZED,
        target=make_target(),
        reason="Inspect chart framing",
        occurred_at=local_time,
    )
    assert event.occurred_at == local_time.astimezone(UTC)


def test_failed_audit_can_record_uncertain_execution_state() -> None:
    event = make_audit_event(
        AuditDecision.FAILED,
        execution_performed=True,
    )
    assert event.decision is AuditDecision.FAILED
    assert event.execution_performed is True


def test_completed_audit_requires_completion_evidence() -> None:
    with pytest.raises(ValueError, match="completion_evidence"):
        make_audit_event(AuditDecision.COMPLETED, execution_performed=True)


def test_completed_audit_accepts_matching_evidence_reference() -> None:
    evidence = make_completion_evidence()
    event = IntentAuditEvent(
        intent_id="intent-001",
        action=UIAction.SWITCH_TIMEFRAME,
        decision=AuditDecision.COMPLETED,
        target=make_target(),
        reason="Review the higher timeframe context",
        execution_performed=True,
        completion_evidence=evidence,
    )
    assert event.completion_evidence == evidence


def test_completion_evidence_rejects_mismatched_observed_chart() -> None:
    with pytest.raises(ValueError, match="observed_chart"):
        make_completion_evidence(
            expected_chart=ChartState("XAUUSD", "H4"),
            observed_chart=ChartState("XAUUSD", "M5"),
        )


@pytest.mark.parametrize("digest", ["", "g" * 64, "a" * 63, "a" * 65])
def test_completion_evidence_rejects_invalid_sha256_format(digest: str) -> None:
    with pytest.raises(ValueError, match="64-character hexadecimal"):
        make_completion_evidence(screenshot_sha256=digest)


def test_completion_evidence_requires_aware_capture_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        make_completion_evidence(captured_at=datetime(2026, 12, 15, 12, 1))


def test_completion_evidence_is_bound_to_audit_target() -> None:
    other_target = make_target(window_handle=9999)
    evidence = make_completion_evidence(target=other_target)
    with pytest.raises(ValueError, match="target must match"):
        IntentAuditEvent(
            intent_id="intent-001",
            action=UIAction.SWITCH_TIMEFRAME,
            decision=AuditDecision.COMPLETED,
            target=make_target(),
            reason="Review the higher timeframe context",
            execution_performed=True,
            completion_evidence=evidence,
        )


def test_non_completed_audit_rejects_completion_evidence() -> None:
    with pytest.raises(ValueError, match="only valid for completed"):
        IntentAuditEvent(
            intent_id="intent-001",
            action=UIAction.SWITCH_TIMEFRAME,
            decision=AuditDecision.AUTHORIZED,
            target=make_target(),
            reason="Review the higher timeframe context",
            completion_evidence=make_completion_evidence(),
        )


def test_completion_evidence_is_bound_to_audit_intent_id() -> None:
    evidence = make_completion_evidence()
    mismatched = CompletionEvidenceReference(
        intent_id="different-intent",
        action=evidence.action,
        target=evidence.target,
        expected_chart=evidence.expected_chart,
        observed_chart=evidence.observed_chart,
        screenshot_reference=evidence.screenshot_reference,
        screenshot_sha256=evidence.screenshot_sha256,
        captured_at=evidence.captured_at,
    )
    with pytest.raises(ValueError, match="intent_id must match"):
        IntentAuditEvent(
            intent_id="intent-001",
            action=UIAction.SWITCH_TIMEFRAME,
            decision=AuditDecision.COMPLETED,
            target=make_target(),
            reason="Review the higher timeframe context",
            execution_performed=True,
            completion_evidence=mismatched,
        )


def test_completion_evidence_is_bound_to_audit_action() -> None:
    evidence = make_completion_evidence()
    mismatched = CompletionEvidenceReference(
        intent_id=evidence.intent_id,
        action=UIAction.ZOOM_IN,
        target=evidence.target,
        expected_chart=evidence.expected_chart,
        observed_chart=evidence.observed_chart,
        screenshot_reference=evidence.screenshot_reference,
        screenshot_sha256=evidence.screenshot_sha256,
        captured_at=evidence.captured_at,
    )
    with pytest.raises(ValueError, match="action must match"):
        IntentAuditEvent(
            intent_id="intent-001",
            action=UIAction.SWITCH_TIMEFRAME,
            decision=AuditDecision.COMPLETED,
            target=make_target(),
            reason="Review the higher timeframe context",
            execution_performed=True,
            completion_evidence=mismatched,
        )
