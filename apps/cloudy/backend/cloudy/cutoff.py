"""Filter typed evidence BEFORE retrieval results or their metadata reach the model."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

def utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        ts = datetime.fromisoformat(value)
        return ts.astimezone(timezone.utc) if ts.utcoffset() is not None else None
    except (ValueError, TypeError):
        return None

@dataclass(frozen=True)
class StampedEvidence:
    kind: Literal["observation", "document", "forecast"]
    # First verifiable availability of the exact data version, not the retrieval date.
    available_at: str | None
    observed_at: str | None = None
    issued_at: str | None = None

def allowed_in_replay(evidence: StampedEvidence, as_of: str) -> bool:
    cutoff = utc(as_of)
    available = utc(evidence.available_at)
    if cutoff is None or available is None or available > cutoff:
        return False
    if evidence.kind == "document":
        return True       # Adapter must prove exact archived version date.
    if evidence.kind == "observation":
        observed = utc(evidence.observed_at)
        return observed is not None and observed <= available
    if evidence.kind == "forecast":
        issued = utc(evidence.issued_at)
        return issued is not None and issued <= available
    return False
