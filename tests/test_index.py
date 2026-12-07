import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ragidx import index  # noqa: E402
from ragidx.cli import main  # noqa: E402

NOTES = {
    "access.log": "GET /health 200 upstream timed out retry\n",
    "nginx.md": "Upstream keepalive pool exhausted after a burst of health checks.\n",
    "gzip.txt": "Enable gzip on text responses to shrink log payloads.\n",
}


class TokenizeTest(unittest.TestCase):
    def test_drops_stopwords_and_short_tokens(self):
        self.assertEqual(index.tokenize("The upstream is up"), ["upstream", "up"])

    def test_keeps_dashed_terms(self):
        self.assertEqual(index.tokenize("keep-alive pool"), ["keep-alive", "pool"])


class BuildSearchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "notes"
        self.root.mkdir()
        for name, text in NOTES.items():
            (self.root / name).write_text(text, encoding="utf-8")
        self.db = Path(self.tmp.name) / "idx.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_counts_notes_and_terms(self):
        stats = index.build(self.root, self.db)
        self.assertEqual(stats.notes, 3)
        self.assertGreaterEqual(stats.terms, 10)
        self.assertEqual(stats.skipped, 0)
        self.assertIn(".log", stats.extensions)

    def test_search_ranks_matching_notes(self):
        index.build(self.root, self.db)
        conn = index.connect(self.db)
        try:
            hits = index.search(conn, "upstream", limit=2)
        finally:
            conn.close()
        self.assertEqual(len(hits), 2)
        for hit in hits:
            self.assertIn("upstream", Path(hit.path).read_text(encoding="utf-8").lower())
            self.assertTrue(hit.snippet)

    def test_limit_below_one_returns_nothing(self):
        index.build(self.root, self.db)
        conn = index.connect(self.db)
        try:
            self.assertEqual(index.search(conn, "upstream", limit=0), [])
        finally:
            conn.close()

    def test_unknown_term_returns_nothing(self):
        index.build(self.root, self.db)
        conn = index.connect(self.db)
        try:
            self.assertEqual(index.search(conn, "flurb"), [])
        finally:
            conn.close()


class CliTest(unittest.TestCase):
    def test_build_then_search_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "notes"
            notes.mkdir()
            (notes / "nginx.md").write_text("upstream keepalive pool", encoding="utf-8")
            db = Path(tmp) / "idx.db"
            self.assertEqual(main(["build", str(notes), "--db", str(db)]), 0)
            self.assertEqual(main(["search", "keepalive", "--db", str(db), "--json"]), 0)

    def test_missing_directory_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "idx.db"
            absent = Path(tmp) / "absent"
            self.assertEqual(main(["build", str(absent), "--db", str(db)]), 2)
