"""Immutable evidence-backed analysis report data contract.

Responsibility: Define the AnalysisReport structure and its dictionary representation.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field
from datetime import datetime

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation


@dataclass(frozen=True)
class AnalysisReport:
    """Store observations, optional visual evidence, and an analysis conclusion."""

    observations: tuple[Observation, ...]
    conclusion: str
    evidence: VisualEvidence | None = None
    timestamp: datetime = field(default_factory=datetime.now)
    evidence_id: int | None = None

    def __post_init__(self) -> None:
        """Validate the persisted evidence reference without breaking legacy reports."""
        if self.evidence_id is None:
            return
        if isinstance(self.evidence_id, bool) or not isinstance(self.evidence_id, int):
            raise TypeError("evidence_id must be an integer or None")
        if self.evidence_id <= 0:
            raise ValueError("evidence_id must be positive")
        if self.evidence is None:
            raise ValueError("evidence_id requires attached visual evidence")

    def to_dict(self) -> dict[str, object]:
        """Return a plain dictionary without performing I/O or analysis."""
        observations = [
            {
                "source": observation.source,
                "timestamp": observation.timestamp.isoformat(),
                "confidence": observation.confidence,
                "data": dict(observation.data),
            }
            for observation in self.observations
        ]

        evidence: dict[str, object] | None = None
        if self.evidence is not None:
            evidence = {
                "image_path": self.evidence.image_path.as_posix(),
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
