"""Unit tests for Steve's fork additions. Run from server/:
    .venv/Scripts/python.exe -m unittest discover -s lb_tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import lb_readonly  # noqa: E402
from lb_tickets import TicketStore, valid_player_name  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class TicketStoreTest(unittest.TestCase):
    def test_ticket_is_single_use(self):
        store = TicketStore(ttl_seconds=60, clock=FakeClock())
        ticket = store.issue("lb-ana", "steve", "legends")
        entry = store.redeem(ticket)
        self.assertIsNotNone(entry)
        self.assertEqual(("lb-ana", "steve", "legends"), (entry.player, entry.creator, entry.room))
        self.assertIsNone(store.redeem(ticket))

    def test_ticket_expires(self):
        clock = FakeClock()
        store = TicketStore(ttl_seconds=60, clock=clock)
        ticket = store.issue("lb-ana", "steve", "legends")
        clock.now += 61
        self.assertIsNone(store.redeem(ticket))

    def test_unknown_and_empty_tickets(self):
        store = TicketStore(clock=FakeClock())
        self.assertIsNone(store.redeem("nope"))
        self.assertIsNone(store.redeem(""))
        self.assertIsNone(store.redeem(None))

    def test_expired_tickets_are_purged(self):
        clock = FakeClock()
        store = TicketStore(ttl_seconds=10, clock=clock)
        store.issue("lb-a", "steve", "r")
        clock.now += 11
        store.issue("lb-b", "steve", "r")
        self.assertEqual(1, store.pending())

    def test_tickets_are_long_and_distinct(self):
        store = TicketStore(clock=FakeClock())
        a = store.issue("lb-a", "steve", "r")
        b = store.issue("lb-a", "steve", "r")
        self.assertNotEqual(a, b)
        self.assertGreaterEqual(len(a), 40)

    def test_player_names(self):
        self.assertTrue(valid_player_name("lb-ana"))
        self.assertTrue(valid_player_name("lb-hero_1"))
        self.assertFalse(valid_player_name("steve"))
        self.assertFalse(valid_player_name("lb-"))
        self.assertFalse(valid_player_name("lb-Ana"))
        self.assertFalse(valid_player_name("lb-a/b"))
        self.assertFalse(valid_player_name(None))


class ReadOnlyTest(unittest.TestCase):
    def setUp(self):
        lb_readonly.reset()

    def test_dm_is_never_blocked(self):
        self.assertFalse(lb_readonly.blocks(True, True, ("shape", "update_shape_positions")))

    def test_awake_room_blocks_nothing(self):
        self.assertFalse(lb_readonly.blocks(False, False, ("shape", "update_shape_positions")))

    def test_hibernated_player_writes_are_blocked(self):
        for key in [("shape", "update_shape_positions"), ("chat", "add_chat_message"), ("note", "add_shape")]:
            self.assertTrue(lb_readonly.blocks(False, True, key))

    def test_hibernated_player_reads_are_allowed(self):
        for key in [("location", "_load_location"), ("location", "load_location"), ("note", "get_note")]:
            self.assertFalse(lb_readonly.blocks(False, True, key))

    def test_handler_key_uses_last_module_part(self):
        def update_shape_positions():
            pass

        update_shape_positions.__module__ = "src.api.socket.shape"
        self.assertEqual(("shape", "update_shape_positions"), lb_readonly.handler_key(update_shape_positions))

    def test_hibernate_cache_loads_once_then_follows_set(self):
        calls = []

        def load():
            calls.append(1)
            return True

        self.assertTrue(lb_readonly.is_hibernated(7, load))
        self.assertTrue(lb_readonly.is_hibernated(7, load))
        self.assertEqual(1, len(calls))
        lb_readonly.set_hibernated(7, False)
        self.assertFalse(lb_readonly.is_hibernated(7, load))


if __name__ == "__main__":
    unittest.main()

