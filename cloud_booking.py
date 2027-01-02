"""Bounded, revision-checked single-clinic appointment storage in Supabase.

Keep the proven ledger logic and SQLite uniqueness constraints, but persist the
appointment-only rows in one Postgres JSONB record. The local SQLite connection
is ephemeral, never used as the durable source of truth. All writes use a
compare-and-swap revision so separate workers cannot overwrite one another.
This bounded low-volume pilot backend is not an enterprise appointment system.
"""
from contextlib import contextmanager
import json
import sqlite3

from scheduling import Ledger, SCHEMA, Problem

TABLE = "medica_booking_state"
# Fixed identifiers; values are passed as bound parameters.
TABLES = ("slots", "visits", "events", "chats", "replies", "demos", "requests")
MAX_BYTES = 2_000_000


class CloudLedger(Ledger):
    def __init__(self, client):
        self.site, self.demo, self.client = "clinic", False, client

    def _load(self, c, state):
        if state == {}:
            return
        if (not isinstance(state, dict) or state.get("schema") != 1
                or not isinstance(state.get("tables"), dict)
                or set(state["tables"]) != set(TABLES)
                or len(json.dumps(state, ensure_ascii=False).encode()) > MAX_BYTES):
            raise RuntimeError("Invalid or oversized appointment state.")
        for table in TABLES:
            rows = state["tables"][table]
            count = len(c.execute(f"PRAGMA table_info({table})").fetchall())
            if not isinstance(rows, list) or any(
                not isinstance(row, list) or len(row) != count or row[0] != self.site
                for row in rows
            ):
                raise RuntimeError("Invalid appointment state.")
            c.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in range(count))})", rows)

    def _snapshot(self, c):
        state = {"schema": 1, "tables": {
            table: [list(row) for row in c.execute(f"SELECT * FROM {table}")]
            for table in TABLES
        }}
        if len(json.dumps(state, ensure_ascii=False).encode()) > MAX_BYTES:
            raise Problem("Appointment storage needs maintenance. Please contact the clinic.")
        return state

    @contextmanager
    def transaction(self):
        result = self.client.table(TABLE).select("revision,state").eq("site", self.site).limit(1).execute()
        if not isinstance(result.data, list) or len(result.data) != 1:
            raise RuntimeError("Appointment database not initialized.")
        row = result.data[0]
        revision = row["revision"]
        if type(revision) is not int or revision < 0:
            raise RuntimeError("Invalid appointment revision.")
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.executescript(SCHEMA)
            self._load(c, row["state"])
            baseline = c.total_changes
            c.execute("BEGIN IMMEDIATE")
            yield c
            if c.total_changes != baseline:
                snapshot = self._snapshot(c)
                # No write is confirmed unless Postgres reports exactly one updated row.
                updated = self.client.table(TABLE).update(
                    {"revision": revision + 1, "state": snapshot}
                ).eq("site", self.site).eq("revision", revision).execute()
                if not updated.data or len(updated.data) != 1 or updated.data[0].get("revision") != revision + 1:
                    raise Problem("Another request changed the schedule. Refresh and try again.")
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()
