"""A single-site appointment ledger. No clinical text, names or phone numbers."""

from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SERVICE = "General consultation"
STATES = {"booked": ("arrived", "no-show", "cancelled"), "arrived": ("completed",)}
DAYS = 30


def now():
    return datetime.now(IST).replace(tzinfo=None)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Problem(Exception):
    """Only fixed public errors are safe for this exception."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS slots (
 site TEXT NOT NULL, at TEXT NOT NULL, open INTEGER NOT NULL DEFAULT 1,
 PRIMARY KEY(site,at));
CREATE TABLE IF NOT EXISTS visits (
 site TEXT NOT NULL, ref TEXT NOT NULL, owner TEXT NOT NULL, at TEXT NOT NULL,
 state TEXT NOT NULL, channel TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(site,ref));
CREATE UNIQUE INDEX IF NOT EXISTS reserved_time ON visits(site,at) WHERE state!='cancelled';
CREATE UNIQUE INDEX IF NOT EXISTS one_future ON visits(site,owner) WHERE state IN ('booked','arrived');
CREATE TABLE IF NOT EXISTS events (
 site TEXT, actor TEXT, action TEXT, target TEXT, stamp TEXT);
CREATE TABLE IF NOT EXISTS chats (
 site TEXT, owner TEXT, state TEXT, stamp TEXT, PRIMARY KEY(site,owner));
CREATE TABLE IF NOT EXISTS replies (
 site TEXT, owner TEXT, sid TEXT, reply TEXT, stamp TEXT, PRIMARY KEY(site,owner,sid));
CREATE TABLE IF NOT EXISTS demos (
 site TEXT, id TEXT, clinic TEXT, email TEXT, stamp TEXT, handled INTEGER DEFAULT 0, PRIMARY KEY(site,id));
CREATE UNIQUE INDEX IF NOT EXISTS demo_once ON demos(site,lower(email)) WHERE handled=0;
CREATE TABLE IF NOT EXISTS requests (
 site TEXT, owner TEXT, key TEXT, output TEXT, stamp TEXT, PRIMARY KEY(site,owner,key));
"""


class Ledger:
    def __init__(self, path, site, demo=False):
        self.site, self.demo, self.path = site, demo, Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=True)
        with self.transaction() as c:
            c.executescript(SCHEMA)
        if demo:
            with self.transaction() as c:
                today = now().date()
                c.executemany(
                    "INSERT OR IGNORE INTO slots(site,at) VALUES (?,?)",
                    (
                        (site, f"{today+timedelta(days=d)}T{t}")
                        for d in range(8)
                        for t in (
                            "09:00",
                            "09:30",
                            "10:00",
                            "10:30",
                            "11:00",
                            "14:00",
                            "14:30",
                            "15:00",
                            "16:30",
                        )
                    ),
                )

    @contextmanager
    def transaction(self):
        c = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def log(self, c, actor, action, target=""):
        c.execute(
            "INSERT INTO events VALUES(?,?,?,?,?)",
            (self.site, actor, action, target, now().isoformat()),
        )

    def available(self, c):
        return [
            r[0]
            for r in c.execute(
                """
        SELECT at FROM slots s WHERE site=? AND open=1 AND at>? AND at<=?
        AND NOT EXISTS (SELECT 1 FROM visits v WHERE v.site=s.site AND v.at=s.at
                        AND v.state!='cancelled') ORDER BY at""",
                (self.site, now().isoformat(), (now() + timedelta(days=DAYS)).isoformat()),
            )
        ]

    def current(self, c, owner):
        c.execute(
            """UPDATE visits SET state='missed' WHERE site=? AND state='booked' AND at<?""",
            (self.site, (now() - timedelta(hours=2)).isoformat()),
        )
        row = c.execute(
            """SELECT ref,at,state,channel FROM visits WHERE site=? AND owner=?
                          AND state IN ('booked','arrived')""",
            (self.site, owner),
        ).fetchone()
        return dict(row) if row else None

    def change(self, c, owner, action, at="", ref="", channel="Web", previous=""):
        old = self.current(c, owner)
        if action == "book" and old:
            raise Problem("You already have a visit. Use Reschedule to change it.")
        if action in ("move", "cancel"):
            if (
                not old
                or old["ref"] != ref
                or old["state"] != "booked"
                or old["at"] != previous
                or old["at"] <= now().isoformat()
            ):
                raise Problem("This visit changed or has started. Refresh or contact the clinic.")
        if action == "cancel":
            c.execute(
                "UPDATE visits SET state='cancelled' WHERE site=? AND ref=?", (self.site, ref)
            )
        elif action in ("book", "move"):
            if at not in self.available(c):
                raise Problem("That time is unavailable. Choose another time.")
            if action == "move":
                c.execute("UPDATE visits SET at=? WHERE site=? AND ref=?", (at, self.site, ref))
            else:
                ref = secrets.token_hex(5).upper()
                c.execute(
                    "INSERT INTO visits VALUES(?,?,?,?,?,?,?)",
                    (self.site, ref, owner, at, "booked", channel, now().isoformat()),
                )
        else:
            raise Problem("Unknown booking action.")
        self.log(c, owner, action, ref)
        return self.current(c, owner)

    def web(self, owner, data):
        key = data.get("key", "")
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9-]{16,64}", key):
            raise Problem("Refresh this page to continue.")
        with self.transaction() as c:
            c.execute(
                "DELETE FROM requests WHERE stamp<?", ((now() - timedelta(days=2)).isoformat(),)
            )
            row = c.execute(
                "SELECT output FROM requests WHERE site=? AND owner=? AND key=?",
                (self.site, owner, key),
            ).fetchone()
            if row:
                return json.loads(row[0])
            if data.get("consent") is not True:
                raise Problem("Confirm your selection first.")
            if data.get("action") == "demo":
                clinic, email = data.get("clinic"), data.get("email")
                if (
                    not isinstance(clinic, str)
                    or not 2 <= len(clinic.strip()) <= 100
                    or not isinstance(email, str)
                    or len(email) > 254
                    or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
                ):
                    raise Problem("Enter a clinic name and valid work email.")
                c.execute(
                    "INSERT OR IGNORE INTO demos(site,id,clinic,email,stamp) VALUES (?,?,?,?,?)",
                    (self.site, secrets.token_hex(8), clinic.strip(), email, now().isoformat()),
                )
                result = {"saved": True}
            else:
                result = {
                    "visit": self.change(
                        c,
                        owner,
                        data.get("action"),
                        data.get("at"),
                        data.get("ref"),
                        previous=data.get("previous"),
                    )
                }
            c.execute(
                "INSERT INTO requests VALUES(?,?,?,?,?)",
                (self.site, owner, key, json.dumps(result), now().isoformat()),
            )
            return result

    def board(self, actor):
        with self.transaction() as c:
            self.current(c, "")
            self.log(c, actor, "schedule_read")
            visits = [
                dict(r)
                for r in c.execute(
                    """SELECT ref,at,state,channel FROM visits WHERE site=?
                       AND at>=? ORDER BY at""",
                    (self.site, str(now().date() - timedelta(days=7))),
                )
            ]
            demos = [
                dict(r)
                for r in c.execute(
                    "SELECT id,clinic,email,stamp FROM demos WHERE site=? AND handled=0 ORDER BY stamp",
                    (self.site,),
                )
            ]
            return visits, self.available(c), demos

    def publish(self, actor, first, last):
        """Publish an inclusive sequence of start times on a single clinic day."""
        try:
            start, end = [datetime.strptime(t, "%Y-%m-%dT%H:%M") for t in (first, last)]
        except (ValueError, TypeError):
            raise Problem("Check the hours.")
        if not (
            now() < start <= end <= now() + timedelta(days=DAYS)
            and start.date() == end.date()
            and start.minute in (0, 30)
            and end.minute in (0, 30)
        ):
            raise Problem("Choose future half-hour times on the same day, in the next 30 days.")
        with self.transaction() as c:
            while start <= end:
                c.execute(
                    "INSERT INTO slots VALUES(?,?,1) ON CONFLICT(site,at) DO UPDATE SET open=1",
                    (self.site, start.isoformat(timespec="minutes")),
                )
                start += timedelta(minutes=30)
            self.log(c, actor, "publish", first + "/" + last)

    def staff(self, actor, action, target, expected=None):
        with self.transaction() as c:
            if action in ("open", "close"):
                try:
                    at = datetime.strptime(target, "%Y-%m-%dT%H:%M")
                except (ValueError, TypeError):
                    raise Problem("Invalid appointment time.")
                if (
                    not now() < at <= now() + timedelta(days=DAYS)
                    or at.minute not in (0, 30)
                    or at.isoformat(timespec="minutes") != target
                ):
                    raise Problem("Choose a future half-hour slot in the next 30 days.")
                if c.execute(
                    "SELECT 1 FROM visits WHERE site=? AND at=? AND state!='cancelled'",
                    (self.site, target),
                ).fetchone():
                    raise Problem("This time is already booked.")
                c.execute(
                    "INSERT INTO slots VALUES(?,?,?) ON CONFLICT(site,at) DO UPDATE SET open=excluded.open",
                    (self.site, target, int(action == "open")),
                )
            elif action == "handled":
                if not c.execute(
                    "UPDATE demos SET handled=1 WHERE site=? AND id=? AND handled=0",
                    (self.site, target),
                ).rowcount:
                    raise Problem("Request has already changed.")
            else:
                row = c.execute(
                    "SELECT at,state FROM visits WHERE site=? AND ref=?", (self.site, target)
                ).fetchone()
                if not row or row["at"] != expected or action not in STATES.get(row["state"], ()):
                    raise Problem("Refresh the list. This appointment has changed.")
                if action == "no-show" and row["at"] > now().isoformat():
                    raise Problem("This appointment has not started yet.")
                if action == "arrived" and row["at"][:10] != str(now().date()):
                    raise Problem("Mark arrival on the scheduled day.")
                c.execute(
                    "UPDATE visits SET state=? WHERE site=? AND ref=?", (action, self.site, target)
                )
            self.log(c, actor, action, target)
