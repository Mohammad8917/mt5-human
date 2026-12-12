"""Entry point for MT5-Human.

Responsibility: Provide the main() entry point.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.core.application import Application


def main() -> None:
    """Run the application."""
    Application().run()


if __name__ == "__main__":
    main()
