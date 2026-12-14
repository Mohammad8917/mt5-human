"""Shared UTC timestamp normalization for public data contracts.

Responsibility: Normalize naive and timezone-aware datetimes to UTC.
Dependencies: datetime
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from datetime import UTC, datetime, tzinfo


def normalize_utc(value: datetime) -> datetime:
    """Treat naive datetimes as UTC and convert aware values to UTC."""
    if not isinstance(value, datetime):
        raise TypeError("timestamp must be a datetime instance")
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def to_display_timezone(value: datetime, target_timezone: tzinfo | None = None) -> datetime:
    """Convert a UTC-normalized timestamp only at the presentation boundary.

    When no timezone is supplied, the operating system's local timezone is used.
    """
    normalized = normalize_utc(value)
    return (
        normalized.astimezone(target_timezone)
        if target_timezone is not None
        else normalized.astimezone()
    )
