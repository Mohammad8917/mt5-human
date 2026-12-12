"""Command-line interface package.

Responsibility: Export the supported read-only interface panels.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.interface.dashboard import Dashboard
from mt5_human.interface.terminal_panel import TerminalPanel

__all__ = ["Dashboard", "TerminalPanel"]
