"""Enforce the allow-list before any user-interface interaction.

Responsibility: Authorize only explicitly permitted UI action names.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field

from mt5_human.interaction.permissions.allowed_actions import AllowedActions


@dataclass(frozen=True)
class InteractionGuard:
    """Provide fail-closed checks for UI interaction requests."""

    policy: AllowedActions = field(default_factory=AllowedActions)

    def is_allowed(self, action: str) -> bool:
        """Return False for denied, unknown, or malformed action names."""
        return self.policy.is_allowed(action)

    def require_allowed(self, action: str) -> None:
        """Raise PermissionError unless the action is explicitly permitted."""
        if not self.is_allowed(action):
            raise PermissionError(f"Interaction action is not permitted: {action!r}")
