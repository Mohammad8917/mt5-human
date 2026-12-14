"""Immutable evidence-backed analysis report data contract.

Responsibility: Define the AnalysisReport structure and its dictionary representation.
Dependencies: dataclasses; datetime; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.contracts.time
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.contracts.time import normalize_utc


@dataclass(frozen=True)
class AnalysisReport:
    """Store observations, optional visual evidence, and an analysis conclusion."""

    observations: tuple[Observation, ...]
    conclusion: str
    evidence: VisualEvidence | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    evidence_id: int | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        """Freeze and validate the report's observation collection and UTC time."""
        if not isinstance(self.conclusion, str):
            raise TypeError("conclusion must be a string")
        if not isinstance(self.observations, (tuple, list)):
            raise TypeError("observations must be a tuple or list of Observation")
        observations = tuple(self.observations)
        if any(not isinstance(item, Observation) for item in observations):
            raise TypeError("observations must contain only Observation instances")
        if self.evidence is not None and not isinstance(self.evidence, VisualEvidence):
            raise TypeError("evidence must be a VisualEvidence instance or None")
        if self.evidence_id is not None:
            if isinstance(self.evidence_id, bool) or not isinstance(self.evidence_id, int):
                raise TypeError("evidence_id must be an integer or None")
            if self.evidence_id <= 0:
                raise ValueError("evidence_id must be positive")
        if not isinstance(self.timestamp, datetime):
            raise TypeError("timestamp must be a datetime instance")
        object.__setattr__(self, "observations", observations)
        object.__setattr__(self, "timestamp", normalize_utc(self.timestamp))

    def to_dict(self) -> dict[str, object]:
        """Return a plain dictionary without performing I/O or analysis."""
        observations = [
            observation.to_dict() for observation in self.observations
        ]

        evidence: dict[str, object] | None = None
        if self.evidence is not None:
            evidence = {
                "image_path": (
                    self.evidence.image_path.as_posix()
                    if self.evidence.image_path is not None
                    else None
                ),
                "timestamp": self.evidence.timestamp.isoformat(),
                "region": (
                    list(self.evidence.region)
                    if self.evidence.region is not None
                    else None
                ),
                "integrity_hash": self.evidence.integrity_hash,
            }

        return {
            "observations": observations,
            "evidence": evidence,
            "evidence_id": self.evidence_id,
            "conclusion": self.conclusion,
            "timestamp": self.timestamp.isoformat(),
        }
