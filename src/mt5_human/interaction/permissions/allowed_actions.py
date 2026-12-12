"""Define the immutable allow-list and deny-list for UI actions.

Responsibility: Store permitted and explicitly forbidden interaction action names.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field

from mt5_human.manual_trading.trading_policy import TradingPolicy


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
    forbidden: frozenset[str] = field(default_factory=lambda: TradingPolicy.ORDER_ACTIONS)

    def __post_init__(self) -> None:
        """Require immutable, normalized action sets at construction time."""
        for name, actions in (("allowed", self.allowed), ("forbidden", self.forbidden)):
            if not isinstance(actions, frozenset):
                raise TypeError(f"{name} actions must be a frozenset")
            if any(
                not isinstance(action, str)
                or not action
                or action != action.strip().lower()
                for action in actions
            ):
                raise ValueError(f"{name} actions must be non-empty normalized strings")

    def is_allowed(self, action: str) -> bool:
        """Return whether an action is explicitly allow-listed and not denied."""
        if not isinstance(action, str):
            return False

        normalized = action.strip().lower()
        return bool(
            normalized
            and normalized in self.allowed
            and normalized not in self.forbidden
            and normalized not in TradingPolicy.ORDER_ACTIONS
        )
