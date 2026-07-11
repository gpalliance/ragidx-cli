"""Dataclasses shared by the keyword index."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Note:
    """One text file discovered while walking the notes directory."""

    path: Path
    text: str
    words: int


@dataclass(frozen=True)
class Hit:
    """A scored search result with a short body excerpt."""

    path: str
    score: float
    snippet: str


@dataclass
class IndexStats:
    """Counters reported after an index build."""

    notes: int = 0
    terms: int = 0
    skipped: int = 0
    extensions: dict = field(default_factory=dict)
