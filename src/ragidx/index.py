"""Keyword index build and lookup backed by sqlite3."""

import math
import re
import sqlite3
from pathlib import Path

from .model import Hit, IndexStats, Note

SPLIT_RE = re.compile(r"[^a-z0-9_-]+")
TEXT_EXTENSIONS = (".md", ".txt", ".rst", ".log", ".conf")

STOPWORDS = frozenset(
    """
    a an and are as at be but by for from has have if in into is it its
    of on or that the their then there these they this to was were will with
    """.split()
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    words INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (term, doc_id)
);
CREATE INDEX IF NOT EXISTS postings_term_idx ON postings (term);
"""


def tokenize(text):
    """Lowercase and split text into indexable terms."""
    return [
        term
        for term in SPLIT_RE.split(text.lower())
        if len(term) > 1 and term not in STOPWORDS
    ]


def iter_notes(root):
    """Yield every readable text note under root, in path order."""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(f"notes directory not found: {root}")
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        yield Note(path=path, text=text, words=len(text.split()))


def connect(db_path):
    """Open a sqlite connection with row access by column name."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def build(root, db_path):
    """Rebuild the index at db_path from the notes under root."""
    notes = list(iter_notes(root))
    stats = IndexStats()
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.execute("DELETE FROM postings")
        conn.execute("DELETE FROM documents")
        for note in notes:
            terms = tokenize(note.text)
            if not terms:
                stats.skipped += 1
                continue
            cursor = conn.execute(
                "INSERT INTO documents (path, body, words) VALUES (?, ?, ?)",
                (str(note.path), note.text, note.words),
            )
            counts = {}
            for term in terms:
                counts[term] = counts.get(term, 0) + 1
            conn.executemany(
                "INSERT INTO postings (term, doc_id, tf) VALUES (?, ?, ?)",
                [(term, cursor.lastrowid, tf) for term, tf in counts.items()],
            )
            stats.notes += 1
            suffix = note.path.suffix.lower()
            stats.extensions[suffix] = stats.extensions.get(suffix, 0) + 1
        stats.terms = conn.execute(
            "SELECT COUNT(DISTINCT term) FROM postings"
        ).fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return stats


def snippet(body, terms, width=72):
    """Return a flat excerpt of body around the first matching term."""
    flat = " ".join(body.split())
    lowered = flat.lower()
    position = -1
    for term in terms:
        found = lowered.find(term)
        if found >= 0:
            position = found
            break
    if position < 0:
        return flat[:width]
    start = max(position - width // 3, 0)
    return flat[start : start + width].strip()


def search(conn, query, limit=5):
    """Rank documents for query and return at most limit hits."""
    terms = tokenize(query)
    if not terms or limit < 1:
        return []
    placeholders = ",".join("?" for _ in terms)
    rows = conn.execute(
        f"""
        SELECT p.term, p.doc_id, p.tf, d.path, d.body, d.words
        FROM postings p
        JOIN documents d ON d.id = p.doc_id
        WHERE p.term IN ({placeholders})
        """,
        terms,
    ).fetchall()
    scores = {}
    bodies = {}
    for row in rows:
        weight = row["tf"] / math.log(2 + max(row["words"], 1))
        scores[row["doc_id"]] = scores.get(row["doc_id"], 0.0) + weight
        bodies[row["doc_id"]] = (row["path"], row["body"])
    ranked = sorted(scores.items(), key=lambda item: (-item[1], bodies[item[0]][0]))
    hits = []
    for doc_id, score in ranked[:limit]:
        path, body = bodies[doc_id]
        hits.append(Hit(path=path, score=round(score, 4), snippet=snippet(body, terms)))
    return hits
