"""Visual evidence data contract.

Responsibility: Define the immutable VisualEvidence data structure.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class VisualEvidence:
    """Represent an image and its optional visual evidence metadata."""

    image_path: Path
    timestamp: datetime = field(default_factory=datetime.now)
    region: tuple[int, int, int, int] | None = None
    integrity_hash: str | None = None

    def exists(self) -> bool:
        """Return whether the referenced image path exists."""
        return self.image_path.exists()
