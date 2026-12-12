"""Tests for fail-closed interaction and manual trading safety.

Responsibility: Verify that only safe UI actions can be authorized.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import FrozenInstanceError

import pytest

from mt5_human.interaction.permissions import AllowedActions, InteractionGuard
from mt5_human.manual_trading import TradingPolicy


def test_default_allow_list_contains_only_safe_ui_actions() -> None:
    policy = AllowedActions()
    assert policy.allowed == frozenset(
        {"switch_symbol", "switch_timeframe", "zoom_in", "zoom_out", "scroll"}
    )


def test_default_deny_list_contains_order_actions() -> None:
    policy = AllowedActions()
    assert policy.forbidden == TradingPolicy.ORDER_ACTIONS


@pytest.mark.parametrize(
    "action",
    ["switch_symbol", "switch_timeframe", "zoom_in", "zoom_out", "scroll"],
)
def test_safe_actions_are_allowed(action: str) -> None:
    assert AllowedActions().is_allowed(action)


@pytest.mark.parametrize(
    "action",
    ["buy", "sell", "close", "modify", "new_order", "one_click_trading"],
)
def test_order_actions_are_forbidden(action: str) -> None:
    assert not AllowedActions().is_allowed(action)


@pytest.mark.parametrize("action", ["", "unknown", "place_order", "execute_order"])
def test_unknown_actions_fail_closed(action: str) -> None:
    assert not AllowedActions().is_allowed(action)


@pytest.mark.parametrize("action", [None, 1, True, object()])
def test_non_string_actions_are_rejected(action: object) -> None:
    assert not AllowedActions().is_allowed(action)  # type: ignore[arg-type]


def test_action_names_are_trimmed_and_case_insensitive() -> None:
    policy = AllowedActions()
    assert policy.is_allowed("  SWITCH_SYMBOL ")
    assert not policy.is_allowed(" BUY ")


def test_allow_list_and_deny_list_are_immutable() -> None:
    policy = AllowedActions()
    with pytest.raises(FrozenInstanceError):
        policy.allowed = frozenset()  # type: ignore[misc]
    assert isinstance(policy.allowed, frozenset)
    assert isinstance(policy.forbidden, frozenset)


def test_action_policy_rejects_mutable_sets() -> None:
    with pytest.raises(TypeError, match="allowed actions must be a frozenset"):
        AllowedActions(allowed={"scroll"})  # type: ignore[arg-type]


def test_action_policy_rejects_non_normalized_names() -> None:
    with pytest.raises(ValueError, match="normalized strings"):
        AllowedActions(allowed=frozenset({" Scroll "}))


def test_deny_list_wins_if_policy_sets_overlap() -> None:
    policy = AllowedActions(
        allowed=frozenset({"buy", "scroll"}),
        forbidden=frozenset({"buy"}),
    )
    assert not policy.is_allowed("buy")
    assert policy.is_allowed("scroll")


def test_guard_allows_explicitly_permitted_action() -> None:
    assert InteractionGuard().is_allowed("scroll")


def test_guard_rejects_order_action() -> None:
    assert not InteractionGuard().is_allowed("buy")


@pytest.mark.parametrize("action", sorted(TradingPolicy.ORDER_ACTIONS))
def test_guard_rejects_every_order_action_alias(action: str) -> None:
    assert not InteractionGuard().is_allowed(action)


def test_guard_rejects_unknown_action() -> None:
    assert not InteractionGuard().is_allowed("drag_window")


def test_guard_raises_for_forbidden_action() -> None:
    with pytest.raises(PermissionError):
        InteractionGuard().require_allowed("sell")


def test_guard_raises_for_unknown_action() -> None:
    with pytest.raises(PermissionError):
        InteractionGuard().require_allowed("unknown")


def test_guard_does_not_raise_for_safe_action() -> None:
    assert InteractionGuard().require_allowed("zoom_in") is None


def test_trading_policy_requires_manual_control() -> None:
    policy = TradingPolicy()
    assert policy.manual_control_required


def test_automated_order_execution_is_disabled() -> None:
    assert not TradingPolicy().automated_order_execution_enabled


@pytest.mark.parametrize(
    "action",
    [
        "buy",
        "sell",
        "close",
        "modify",
        "new_order",
        "one_click_trading",
        "place_order",
        "submit_order",
        "send_order",
        "execute_order",
        "cancel_order",
        "close_position",
        "modify_position",
    ],
)
def test_trading_policy_identifies_order_actions(action: str) -> None:
    assert TradingPolicy().is_order_action(action)


def test_trading_policy_does_not_identify_safe_navigation_as_order() -> None:
    assert not TradingPolicy().is_order_action("switch_symbol")


def test_trading_policy_never_permits_automated_actions() -> None:
    policy = TradingPolicy()
    assert not policy.is_automated_order_permitted("switch_symbol")
    assert not policy.is_automated_order_permitted("buy")


def test_manual_policy_is_immutable() -> None:
    policy = TradingPolicy()
    with pytest.raises(FrozenInstanceError):
        policy.manual_control_required = False  # type: ignore[misc]


@pytest.mark.parametrize("action", [None, 1, True, object()])
def test_trading_policy_rejects_non_string_action_names(action: object) -> None:
    """Non-string action values are not classified as order actions."""
    assert not TradingPolicy().is_order_action(action)  # type: ignore[arg-type]
