"""Define the manual-only trading safety policy.

Responsibility: Declare order-related actions and prohibit automated execution.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class TradingPolicy:
    """Represent the non-configurable manual-control trading policy."""

    ORDER_ACTIONS: ClassVar[frozenset[str]] = frozenset(
        {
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
        }
    )

    @property
    def automated_order_execution_enabled(self) -> bool:
        """Automated order execution is prohibited in this application."""
        return False

    @property
    def manual_control_required(self) -> bool:
        """A human must retain control of every trading decision and order."""
        return True

    def is_order_action(self, action: str) -> bool:
        """Identify order-related action names, including common aliases."""
        if not isinstance(action, str):
            return False
        return action.strip().lower() in self.ORDER_ACTIONS

    def is_automated_order_permitted(self, action: str) -> bool:
        """Never authorize automated order execution, for any action name."""
        del action
        return False
