"""Exercise the real ledger code against a revision-aware Supabase test double."""
from copy import deepcopy
from datetime import datetime
from threading import Lock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cloud_booking import CloudLedger
from scheduling import Problem
from appointment_chat import reply


class SharedState:
    def __init__(self):
        self.row = {"site": "clinic", "revision": 0, "state": {}}
        self.lock = Lock()
        self.lose_next_response = False

    def client(self):
        return SimpleNamespace(table=lambda name: FakeQuery(self))


class FakeQuery:
    def __init__(self, store):
        self.store = store
        self.filters = {}
        self.payload = None

    def select(self, fields):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, count):
        return self

    def update(self, payload):
        self.payload = payload
        return self

    def execute(self):
        with self.store.lock:
            if not all(self.store.row[k] == v for k, v in self.filters.items()):
                return SimpleNamespace(data=[])
            if self.payload is not None:
                self.store.row.update(deepcopy(self.payload))
                if self.store.lose_next_response:
                    self.store.lose_next_response = False
                    raise RuntimeError("Fictional response lost after commit")
            return SimpleNamespace(data=[deepcopy(self.store.row)])


class CloudBookings(TestCase):
    def setUp(self):
        self.store = SharedState()
        self.addCleanup(patch.stopall)
        self.enterContext(patch("scheduling.now", return_value=datetime(2030, 1, 1, 8)))
        self.enterContext(patch("appointment_chat.now", return_value=datetime(2030, 1, 1, 8)))
        self.a, self.b = "2030-01-01T09:00", "2030-01-01T09:30"
        self.db = CloudLedger(self.store.client())
        self.db.publish("test-staff", self.a, self.b)

    def book_data(self, at):
        return dict(action="book", at=at, consent=True, key="fictional-key-12345678")

    def test_two_devices_and_fresh_worker(self):
        visit = self.db.web("phone-a", self.book_data(self.a))["visit"]
        other = CloudLedger(self.store.client())
        with other.transaction() as c:
            self.assertIsNone(other.current(c, "phone-b"))
            self.assertNotIn(self.a, other.available(c))
            self.assertEqual(other.current(c, "phone-a"), visit)
        with self.assertRaises(Problem):
            other.web("phone-b", self.book_data(self.a))
        self.assertEqual(other.board("test-staff")[0][0]["ref"], visit["ref"])

    def test_concurrent_write_is_rejected(self):
        other = CloudLedger(self.store.client())
        with self.assertRaises(Problem):
            with self.db.transaction() as original:
                self.db.change(original, "phone-a", "book", self.a)
                other.web("phone-b", self.book_data(self.a))
        with CloudLedger(self.store.client()).transaction() as c:
            self.assertIsNone(self.db.current(c, "phone-a"))
            self.assertIsNotNone(self.db.current(c, "phone-b"))

    def test_lost_response_retries_same_booking(self):
        self.store.lose_next_response = True
        with self.assertRaises(RuntimeError):
            self.db.web("phone-a", self.book_data(self.a))
        replay = CloudLedger(self.store.client()).web("phone-a", self.book_data(self.a))
        self.assertEqual(len(self.db.board("test-staff")[0]), 1)
        self.assertEqual(replay["visit"]["at"], self.a)

    def test_signed_webhook_logic_uses_same_inventory(self):
        for i, text in enumerate(("BOOK", "1", "1", "YES")):
            result = reply(CloudLedger(self.store.client()), "wa-owner", f"sid-{i}", text)
        self.assertIn("Confirmed", result)
        self.assertEqual(reply(CloudLedger(self.store.client()), "wa-owner", "sid-3", "YES"), result)
        with self.assertRaises(Problem):
            self.db.web("phone-a", self.book_data(self.a))

    def test_corrupt_state_never_resets(self):
        self.store.row["state"] = {"schema": 99, "tables": {}}
        with self.assertRaises(RuntimeError):
            with self.db.transaction():
                pass
        self.assertEqual(self.store.row["state"]["schema"], 99)

    def test_read_only_transaction_does_not_modify_revision(self):
        revision = self.store.row["revision"]
        with self.db.transaction() as c:
            self.assertEqual(len(self.db.available(c)), 2)
        self.assertEqual(self.store.row["revision"], revision)
