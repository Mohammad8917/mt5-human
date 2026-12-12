"""Enforce the allow-list before any user-interface interaction.

Responsibility: Authorize only explicitly permitted, non-order UI actions.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field

from mt5_human.interaction.permissions.allowed_actions import AllowedActions
from mt5_human.manual_trading.trading_policy import TradingPolicy


@dataclass(frozen=True)
class InteractionGuard:
    """Provide fail-closed checks for UI interaction requests."""

    policy: AllowedActions = field(default_factory=AllowedActions)
    trading_policy: TradingPolicy = field(default_factory=TradingPolicy)

    def is_allowed(self, action: str) -> bool:
        """Reject order actions before considering the UI allow-list."""
        if self.trading_policy.is_order_action(action):
            return False
        return self.policy.is_allowed(action)

    def require_allowed(self, action: str) -> None:
        """Raise PermissionError unless the action is explicitly permitted."""
        if not self.is_allowed(action):
            raise PermissionError(f"Interaction action is not permitted: {action!r}")
