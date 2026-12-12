"""Core package: application and lifecycle exports."""

from mt5_human.core.application import Application
from mt5_human.core.lifecycle import Lifecycle, LifecycleState

__version__ = "1.00"
__all__ = ["Application", "Lifecycle", "LifecycleState"]
