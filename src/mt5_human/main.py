"""Entry point for MT5-Human.

Responsibility: Provide the main() entry point.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.core.application import Application
from mt5_human.desktop.terminal_launcher import TerminalLauncher


def main() -> None:
    """Ensure MT5 is running, then run the application."""
    if not TerminalLauncher().launch():
        raise SystemExit("Unable to start or verify the MetaTrader 5 terminal")

    Application().run()


if __name__ == "__main__":
    main()
