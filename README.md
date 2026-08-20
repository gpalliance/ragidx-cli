# ragidx-cli

Keyword index for a folder of local notes. No embeddings, no services: it
tokenizes text, stores term counts in sqlite, and ranks documents by weighted
term frequency. Built for small corpora such as nginx logs and runbooks.

## What it does

- Walks a notes directory and reads `.md`, `.txt`, `.rst`, `.log`, `.conf`
- Lowercases and splits on punctuation, keeping dashed terms like `keep-alive`
- Drops stopwords and one-character tokens before counting
- Writes `documents` and `postings` tables into a single sqlite file
- Rebuilds from scratch each run, so stale rows never linger

## Usage

    PYTHONPATH=src python -m ragidx build notes/ --db idx.db
    PYTHONPATH=src python -m ragidx search "upstream timeout" --limit 3

Sample output:

    0.412  notes/nginx.md
           upstream keepalive pool exhausted after a burst of health checks

## Edge cases

- Files with no indexable terms are counted as skipped, not indexed
- An empty query or a `--limit` below one returns no rows
- Search exits 1 when nothing matches, 2 when the notes directory is missing
- Unknown extensions are ignored even when the file is plain text

## Known limits

- Pure keyword matching: synonyms and typos will miss
- Scores are relative to the current corpus, not comparable across databases
- Whole note bodies are stored for snippets, so very large files bloat the db

## Tests

    PYTHONPATH=src python -m unittest discover -s tests -v
