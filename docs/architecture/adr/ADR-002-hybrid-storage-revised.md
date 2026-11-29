# ADR-002 (revised): Hybrid storage is SQLite + TF-IDF, not SQL + neural embeddings

- **Status:** Accepted (revises the Phase 2 version of ADR-002)
- **Date:** 2026-11-29

## Context
Phase 2 decided on hybrid storage: a SQL store for deterministic queries and a
vector store with neural embeddings for semantic retrieval. No code was written
for it. Phase 3 has two hard constraints: a grader with no API key must run the
system end to end in under a minute, and the evaluation must be repeatable.

## Decision
- SQL half: SQLite, in memory by default (`storage/event_store.py`), schema
  `events` + `event_fields` (entity-attribute-value) so every adapter shares one
  schema.
- Vector half: TF-IDF vectors with cosine similarity in pure Python
  (`retrieval/semantic_index.py`). No extra dependency, no network.

## Consequences
- Runs offline and deterministically; the scaling sweep costs nothing.
- **Trade-off:** TF-IDF matches words, not meaning. "trade loop" will not find
  rows that only say `sell_wood`/`buy_wood` unless the brief uses those words.
  This is listed as a threat to validity in the final evaluation.
- Neural embeddings move to future work; the `SemanticIndex` interface
  (`search(query, k, source)`) is the seam where they would plug in.
