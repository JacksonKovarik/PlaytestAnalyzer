"""
EventStore — REPOSITORY  (SQL half of the hybrid storage, ADR-002 revised)

SQLite (in memory by default) holding PlaytestEvent rows.  It answers the
deterministic questions an LLM is bad at doing over raw text: counts, win
rates, per-action resource deltas, action transitions and impossible values.
SqlSummaryStrategy and HybridRetrievalStrategy render these aggregates as
compact Markdown tables instead of sending every raw row.

Game-specific columns are stored in an entity-attribute-value table
(event_fields) so one schema serves every adapter.
"""

from __future__ import annotations

import sqlite3

from models.playtest_event import PlaytestEvent

_SCHEMA = """
CREATE TABLE events (
    id             INTEGER PRIMARY KEY,
    source         TEXT NOT NULL,
    session_id     TEXT NOT NULL,
    seq            INTEGER NOT NULL,
    action         TEXT NOT NULL,
    event          TEXT,
    outcome        TEXT,
    game_version   TEXT,
    instruction_id TEXT
);
CREATE TABLE event_fields (
    event_id   INTEGER NOT NULL REFERENCES events(id),
    key        TEXT NOT NULL,
    num_value  REAL,
    text_value TEXT
);
CREATE INDEX ix_events_session ON events(source, session_id, seq);
CREATE INDEX ix_fields_key ON event_fields(key, event_id);
"""

_TERMINAL = ("victory", "defeat", "win", "loss", "lose", "draw")


class EventStore:

    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)
        self._events: list[PlaytestEvent] = []

    # ── Writes ────────────────────────────────────────────────────────────────

    def add_events(self, events: list[PlaytestEvent]) -> None:
        cur = self.conn.cursor()
        for ev in events:
            cur.execute(
                "INSERT INTO events (source, session_id, seq, action, event, outcome, "
                "game_version, instruction_id) VALUES (?,?,?,?,?,?,?,?)",
                (ev.source, ev.session_id, ev.seq, ev.action, ev.event, ev.outcome,
                 ev.game_version, ev.instruction_id),
            )
            eid = cur.lastrowid
            for key, val in ev.fields.items():
                if isinstance(val, bool):
                    cur.execute("INSERT INTO event_fields VALUES (?,?,NULL,?)",
                                (eid, key, "true" if val else "false"))
                elif isinstance(val, (int, float)):
                    cur.execute("INSERT INTO event_fields VALUES (?,?,?,NULL)", (eid, key, val))
                elif val not in ("", None):
                    cur.execute("INSERT INTO event_fields VALUES (?,?,NULL,?)", (eid, key, str(val)))
        self.conn.commit()
        self._events.extend(events)

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def events(self) -> list[PlaytestEvent]:
        return list(self._events)

    def count(self, source: str | None = None) -> int:
        if source:
            return self.conn.execute("SELECT COUNT(*) FROM events WHERE source=?", (source,)).fetchone()[0]
        return self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    def sources(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT DISTINCT source FROM events ORDER BY source")]

    def source_overview(self) -> list[dict]:
        sql = """
        SELECT source,
               COUNT(DISTINCT session_id)  AS sessions,
               COUNT(*)                    AS events,
               COUNT(DISTINCT action)      AS distinct_actions,
               ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT session_id), 1) AS events_per_session
        FROM events GROUP BY source ORDER BY source
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def session_outcomes(self) -> list[dict]:
        """Final outcome of every session plus per-source win rate."""
        sql = """
        WITH last AS (
            SELECT source, session_id, MAX(seq) AS last_seq, COUNT(*) AS length
            FROM events GROUP BY source, session_id
        )
        SELECT l.source, l.session_id, l.length,
               COALESCE(NULLIF(e.outcome, ''), 'unknown') AS final_outcome
        FROM last l JOIN events e
          ON e.source = l.source AND e.session_id = l.session_id AND e.seq = l.last_seq
        ORDER BY l.source, l.session_id
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def win_rates(self) -> list[dict]:
        rows = self.session_outcomes()
        out = []
        for src in sorted({r["source"] for r in rows}):
            mine = [r for r in rows if r["source"] == src]
            terminal = [r for r in mine if r["final_outcome"].lower() in _TERMINAL]
            wins = [r for r in terminal if r["final_outcome"].lower() in ("victory", "win")]
            out.append({
                "source": src,
                "sessions": len(mine),
                "finished": len(terminal),
                "wins": len(wins),
                "win_rate": round(len(wins) / len(terminal), 2) if terminal else None,
                "mean_length": round(sum(r["length"] for r in mine) / len(mine), 1),
            })
        return out

    def action_frequency(self) -> list[dict]:
        sql = """
        SELECT source, action, COUNT(*) AS n,
               ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY source), 1) AS pct
        FROM events GROUP BY source, action ORDER BY source, n DESC, action
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def action_transitions(self, top: int = 8) -> list[dict]:
        """Most common consecutive action pairs per source (reveals loops)."""
        sql = """
        WITH seqd AS (
            SELECT source, session_id, action,
                   LEAD(action) OVER (PARTITION BY source, session_id ORDER BY seq) AS next_action
            FROM events
        ), counted AS (
            SELECT source, action || ' -> ' || next_action AS transition, COUNT(*) AS n,
                   ROW_NUMBER() OVER (PARTITION BY source ORDER BY COUNT(*) DESC,
                                      action || next_action) AS rk
            FROM seqd WHERE next_action IS NOT NULL
            GROUP BY source, action, next_action
        )
        SELECT source, transition, n FROM counted WHERE rk <= ? ORDER BY source, n DESC
        """
        return [dict(r) for r in self.conn.execute(sql, (top,))]

    def numeric_keys(self) -> list[str]:
        sql = "SELECT DISTINCT key FROM event_fields WHERE num_value IS NOT NULL ORDER BY key"
        return [r[0] for r in self.conn.execute(sql)]

    def action_deltas(self, keys: list[str] | None = None) -> list[dict]:
        """
        Change in every numeric field caused by each action, i.e. value at this
        event minus value at the previous event in the same session.  A build
        action whose resource delta is 0, or a trade whose gold delta is the
        same whatever the quantity, shows up here directly.
        """
        keys = keys if keys is not None else self.numeric_keys()
        if not keys:
            return []
        marks = ",".join("?" * len(keys))
        sql = f"""
        WITH vals AS (
            SELECT e.source, e.session_id, e.seq, e.action, f.key, f.num_value AS v,
                   LAG(f.num_value) OVER (PARTITION BY e.source, e.session_id, f.key
                                          ORDER BY e.seq) AS prev
            FROM events e JOIN event_fields f ON f.event_id = e.id
            WHERE f.num_value IS NOT NULL AND f.key IN ({marks})
        )
        SELECT source, action, key, COUNT(*) AS n,
               ROUND(AVG(v - prev), 2) AS mean_delta,
               MIN(v - prev) AS min_delta, MAX(v - prev) AS max_delta
        FROM vals WHERE prev IS NOT NULL
        GROUP BY source, action, key
        ORDER BY source, action, key
        """
        return [dict(r) for r in self.conn.execute(sql, keys)]

    def numeric_ranges(self) -> list[dict]:
        sql = """
        SELECT e.source, f.key, COUNT(*) AS n, MIN(f.num_value) AS min,
               ROUND(AVG(f.num_value), 2) AS mean, MAX(f.num_value) AS max
        FROM events e JOIN event_fields f ON f.event_id = e.id
        WHERE f.num_value IS NOT NULL
        GROUP BY e.source, f.key ORDER BY f.key, e.source
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def impossible_values(self) -> list[dict]:
        """Events carrying a negative value in any numeric field."""
        sql = """
        SELECT e.source, e.session_id, e.seq, e.action, f.key, f.num_value AS value
        FROM events e JOIN event_fields f ON f.event_id = e.id
        WHERE f.num_value < 0 AND f.key NOT LIKE 'position%' AND f.key NOT LIKE 'camera%'
        ORDER BY e.source, e.session_id, e.seq
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def event_tags(self, top: int = 10) -> list[dict]:
        sql = """
        SELECT source, event, COUNT(*) AS n FROM events
        WHERE event IS NOT NULL AND event <> ''
        GROUP BY source, event ORDER BY source, n DESC, event
        """
        rows = [dict(r) for r in self.conn.execute(sql)]
        return _top_per_source(rows, top)

    def categorical_values(self, top: int = 6, max_distinct: int = 40) -> list[dict]:
        """Top values of low-cardinality text fields (targets, tools, success flags)."""
        sql = """
        WITH card AS (
            SELECT key FROM event_fields WHERE text_value IS NOT NULL
            GROUP BY key HAVING COUNT(DISTINCT text_value) <= ?
        )
        SELECT e.source, f.key, f.text_value AS value, COUNT(*) AS n
        FROM events e JOIN event_fields f ON f.event_id = e.id
        WHERE f.key IN (SELECT key FROM card)
        GROUP BY e.source, f.key, f.text_value
        ORDER BY f.key, e.source, n DESC, value
        """
        rows = [dict(r) for r in self.conn.execute(sql, (max_distinct,))]
        out, seen = [], {}
        for r in rows:
            k = (r["source"], r["key"])
            seen[k] = seen.get(k, 0) + 1
            if seen[k] <= top:
                out.append(r)
        return out


def _top_per_source(rows: list[dict], top: int) -> list[dict]:
    out, seen = [], {}
    for r in rows:
        seen[r["source"]] = seen.get(r["source"], 0) + 1
        if seen[r["source"]] <= top:
            out.append(r)
    return out
