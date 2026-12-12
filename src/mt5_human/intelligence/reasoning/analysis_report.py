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
            "conclusion": self.conclusion,
            "timestamp": self.timestamp.isoformat(),
        }
