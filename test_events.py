"""Tests for the state file and events (no game needed).

Run: python -m unittest test_events -v
"""

import json
import os
import tempfile
import threading
import time
import unittest

import phasmo_state as ps

GHOSTS = ["Spirit", "Wraith", "Phantom", "Poltergeist", "Banshee", "Jinn", "Mare", "Revenant",
          "Shade", "Demon", "Yurei", "Oni", "Yokai", "Hantu", "Goryo", "Myling", "Onryo",
          "The Twins", "Raiju", "Obake", "The Mimic", "Moroi", "Deogen", "Thaye",
          "Gallu", "Dayan", "Obambo", "Kormos", "Aswang", "Deildegast"]


def reading(**kw):
    base = {"phase": "Contract", "players": 1, "sanity": 100, "dead": False, "player_room": "Kitchen",
            "temperature": 10.0, "ghost_type": "Kormos", "ghost_secondary_type": None, "ghost_name": "Eric Barber",
            "favourite_room": "Cooler Room", "ghost_room": "Cooler Room", "hunting": False,
            "hunting_sdk": False, "hunted_recently": False, "speed": 1.7}
    base.update(kw)
    return base


class Runner:
    def __init__(self):
        self.d = ps.EventDetector()
        self.t = 0.0

    def step(self, dt=0.5, **kw):
        self.t += dt
        return [e["type"] for e in self.d.update(reading(**kw), self.t)]


class EventTest(unittest.TestCase):
    def test_round_start_and_end(self):
        r = Runner()
        self.assertEqual(r.step(phase="Lobby"), [])
        self.assertEqual(r.step(), ["round_start"])
        self.assertEqual(r.step(), [])
        self.assertEqual(r.step(phase="Lobby"), ["round_end"])

    def test_hunt_start_end(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        # as seen in game: 0xF3 and 0xD8 change in the same reading
        self.assertEqual(r.step(hunting=True, hunted_recently=True), ["hunt_start"])
        self.assertEqual(r.step(hunting=True, hunted_recently=True), [])
        self.assertEqual(r.step(hunting=False, hunted_recently=True), ["hunt_end"])
        for _ in range(10):   # trailing 0xD8 must not trigger "prevented"
            self.assertEqual(r.step(hunted_recently=True), [])

    def test_prevented_hunt(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(hunted_recently=True), [])          # attempt seen
        for _ in range(3):                                            # 0.5 / 1.0 / 1.5 s
            self.assertEqual(r.step(hunted_recently=True), [])
        self.assertEqual(r.step(hunted_recently=True), ["hunt_prevented"])  # after 2 s
        self.assertEqual(r.step(hunted_recently=True), [])

    def test_attempt_then_late_hunt_is_a_hunt(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        r.step(hunted_recently=True)
        self.assertEqual(r.step(hunting=True, hunted_recently=True), ["hunt_start"])
        for _ in range(6):
            self.assertNotIn("hunt_prevented", r.step(hunting=True, hunted_recently=True))

    def test_sanity_thresholds_once_per_round(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(sanity=49), ["sanity_50"])
        self.assertEqual(r.step(sanity=55), [])
        self.assertEqual(r.step(sanity=48), [])
        self.assertEqual(r.step(sanity=20), ["sanity_25"])
        r.step(phase="Lobby")
        self.assertEqual(r.step(sanity=40), ["round_start", "sanity_50"])

    def test_death(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(dead=True), ["death"])
        self.assertEqual(r.step(dead=True), [])

    def test_room_change_needs_stable_room(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(ghost_room="Hallway"), [])
        self.assertEqual(r.step(ghost_room="Kitchen"), [])      # flickers: start counting again
        out = []
        for _ in range(8):
            out += r.step(ghost_room="Kitchen")
        self.assertEqual(out, ["ghost_room_change"])

    def test_events_never_contain_ghost_type(self):
        for kind, text in ps.EVENT_TEXT.items():
            for g in GHOSTS:
                self.assertNotIn(g, text.format(room="X"), f"{kind} reveals {g}")
        r = Runner(); r.step(phase="Lobby")
        evs = r.d.update(reading(), 99) + r.d.update(reading(hunting=True, dead=True, sanity=10), 100)
        for e in evs:
            for g in GHOSTS:
                self.assertNotIn(g, json.dumps(e, ensure_ascii=False))


class StateTest(unittest.TestCase):
    def test_hint_mode_hides_type(self):
        st = ps.build_state(reading(), "hints")
        self.assertIsNone(st["ghost_type"])
        self.assertIsNone(st["ghost_secondary_type"])
        self.assertEqual(st["favourite_room"], "Cooler Room")
        self.assertNotIn("Kormos", json.dumps(st, ensure_ascii=False))

    def test_all_mode_shows_type(self):
        self.assertEqual(ps.build_state(reading(), "all")["ghost_type"], "Kormos")

    def test_locked_when_not_solo(self):
        st = ps.build_state(reading(players=2), "all", locked=True)
        self.assertEqual(st["phase"], "Locked (not solo)")
        for key in ("ghost_type", "favourite_room", "sanity", "hunting", "ghost_room"):
            self.assertIsNone(st[key])

    def test_missing_fields_are_null(self):
        st = ps.build_state(None, "hints", phase="Game not running")
        self.assertIsNone(st["sanity"])
        self.assertEqual(st["phase"], "Game not running")

    def test_atomic_write_and_append(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            ps.write_state(ps.build_state(reading(), "hints"), path)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["players"], 1)
            self.assertFalse(os.path.exists(path + ".tmp"))
            ev = os.path.join(d, "e.jsonl")
            ps.append_events([ps.event("death", 1.0), ps.event("hunt_start", 2.0)], ev)
            with open(ev, encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertEqual([json.loads(x)["type"] for x in lines], ["death", "hunt_start"])

    def test_state_file_survives_busy_reader(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "state.json")
            ps.write_state({"n": 0}, path)
            stop = threading.Event()

            def read():
                while not stop.is_set():
                    try:
                        with open(path, encoding="utf-8") as f:
                            json.load(f)
                    except PermissionError:
                        pass
                    time.sleep(0.001)
            reader = threading.Thread(target=read)
            reader.start()
            try:
                ok = [ps.write_state({"n": n}, path) for n in range(200)]
            finally:
                stop.set()
                reader.join()
            self.assertTrue(all(ok))


class ResultTest(unittest.TestCase):
    def test_only_after_the_round(self):
        r = ps.RoundResult()
        for t in range(100):
            self.assertIsNone(r.update(reading(dead=t > 50), float(t)))      # nothing after death either
        lobby = reading(phase="Lobby", ghost_type=None, ghost_name=None)
        self.assertIsNone(r.update(lobby, 100.0))
        self.assertIsNone(r.update(lobby, 103.9))
        got = r.update(lobby, 104.0)
        self.assertEqual((got["ghost_type"], got["dead"]), ("Kormos", True))
        self.assertIsNone(r.update(lobby, 200.0))                            # only once

    def test_short_dropout_reveals_nothing(self):
        r = ps.RoundResult()
        for t in range(0, 60, 2):
            phase = "Lobby" if t % 4 else "Contract"
            self.assertIsNone(r.update(reading(phase=phase), float(t)))

    def test_event_has_no_type(self):
        self.assertEqual(set(ps.event("result", 1.0)), {"time", "t", "type", "text"})


class FakeReader:
    """Fake memory for the journal."""
    def __init__(self, states, possible=5):
        import phasmo_reader as pr
        self.names = {0x2000: "JournalController", 0x3000: "EvidenceButton[]"}
        o = pr.OFF
        self.mem = {0x1000 + o["Player.journal"]: 0x2000,
                    0x2000 + o["JournalController.evidenceButtons"]: 0x3000,
                    0x2000 + o["JournalController.possibleGhosts"]: 0x4000,
                    0x4000 + pr.LIST_SIZE: possible, 0x3000 + pr.ARRAY_LENGTH: len(states)}
        for i, st in enumerate(states):
            self.mem[0x3000 + pr.ARRAY_DATA + i * 8] = 0x5000 + i * 0x100
            self.mem[0x5000 + i * 0x100 + o["EvidenceButton.state"]] = st

    def u64(self, a):
        return self.mem.get(a, 0)

    u32 = u64

    def class_name(self, obj):
        return self.names.get(obj)

    def is_a(self, obj, expect):
        return self.names.get(obj) == expect


class JournalTest(unittest.TestCase):
    def poll(self, states):
        import phasmo_reader as pr
        p = pr.Poller(FakeReader(states), None)
        return p.journal(0x1000), p.problems

    def test_three_states(self):
        j, problems = self.poll([1, 1, 2, 0, 0, 0, 0])
        self.assertEqual(j, {"found": ["EMF", "DOTS"], "ruled_out": ["UV"],
                             "open": ["Freezing", "Orb", "Writing", "Spirit Box"], "possible_ghosts": 5, "selected": None})
        self.assertEqual(problems, [])

    def test_wrong_layout_gives_nothing(self):
        for states in ([0, 0, 7, 0, 0, 0, 0], [0, 0, 0]):
            j, problems = self.poll(states)
            self.assertIsNone(j)
            self.assertEqual(len(problems), 1)

    def test_state_file(self):
        j = {"found": ["EMF"], "ruled_out": [], "open": [], "possible_ghosts": 13}
        self.assertEqual(ps.build_state(reading(journal=j), "hints")["journal"], j)
        self.assertIsNone(ps.build_state(reading(journal=j), "hints", locked=True)["journal"])


if __name__ == "__main__":
    unittest.main()
