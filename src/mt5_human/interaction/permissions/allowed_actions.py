"""Define the immutable allow-list and deny-list for UI actions.

Responsibility: Store permitted and explicitly forbidden interaction action names.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AllowedActions:
    """Hold the only UI actions the application may authorize."""

    allowed: frozenset[str] = frozenset(
        {
            "switch_symbol",
            "switch_timeframe",
            "zoom_in",
            "zoom_out",
            "scroll",
        }
    )
    forbidden: frozenset[str] = frozenset(
        {
            "buy",
            "sell",
            "close",
            "modify",
            "new_order",
            "one_click_trading",
        }
    )

    def is_allowed(self, action: str) -> bool:
        """Return whether an action is explicitly allow-listed and not denied."""
        if not isinstance(action, str):
            return False

        normalized = action.strip().lower()
        return bool(
            normalized
            and normalized in self.allowed
            and normalized not in self.forbidden
        )
