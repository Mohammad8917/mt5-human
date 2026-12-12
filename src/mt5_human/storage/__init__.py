"""Storage package public interface.

Responsibility: Export the supported storage connection factory.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.storage.database import get_connection

__all__ = ["get_connection"]
