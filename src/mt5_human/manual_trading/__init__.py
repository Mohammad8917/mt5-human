"""Public interface for the manual-only trading policy.

Responsibility: Export the policy that prohibits automated order execution.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.manual_trading.trading_policy import TradingPolicy

__all__ = ["TradingPolicy"]
