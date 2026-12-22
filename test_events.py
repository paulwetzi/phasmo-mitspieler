"""Tests fuer Statusdatei und Ereignisse (ohne Spiel).

Start: python -m unittest test_events -v
"""

import json
import os
import tempfile
import unittest

import phasmo_state as ps

GHOSTS = ["Spirit", "Wraith", "Phantom", "Poltergeist", "Banshee", "Jinn", "Mare", "Revenant",
          "Shade", "Dämon", "Yurei", "Oni", "Yokai", "Hantu", "Goryo", "Myling", "Onryo",
          "Zwillinge", "Raiju", "Obake", "Mimic", "Moroi", "Deogen", "Thaye",
          "Gallu", "Dayan", "Obambo", "Kormos", "Aswang", "Deildegast"]


def reading(**kw):
    base = {"phase": "Auftrag", "spieler": 1, "sanity": 100, "tot": False, "spielerraum": "Kitchen",
            "temperatur": 10.0, "geist": "Kormos", "geist_zweittyp": None, "geist_name": "Eric Barber",
            "lieblingsraum": "Cooler Room", "geisterraum": "Cooler Room", "jagt": False,
            "jagt_sdk": False, "kuerzlich_gejagt": False, "tempo": 1.7}
    base.update(kw)
    return base


class Runner:
    def __init__(self):
        self.d = ps.EventDetector()
        self.t = 0.0

    def step(self, dt=0.5, **kw):
        self.t += dt
        return [e["typ"] for e in self.d.update(reading(**kw), self.t)]


class EventTest(unittest.TestCase):
    def test_round_start_and_end(self):
        r = Runner()
        self.assertEqual(r.step(phase="Lobby"), [])
        self.assertEqual(r.step(), ["runde_start"])
        self.assertEqual(r.step(), [])
        self.assertEqual(r.step(phase="Lobby"), ["runde_ende"])

    def test_hunt_start_end(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        # wie im Spiel beobachtet: 0xF3 und 0xD8 springen in derselben Lesung
        self.assertEqual(r.step(jagt=True, kuerzlich_gejagt=True), ["jagd_start"])
        self.assertEqual(r.step(jagt=True, kuerzlich_gejagt=True), [])
        self.assertEqual(r.step(jagt=False, kuerzlich_gejagt=True), ["jagd_ende"])
        for _ in range(10):   # Nachlauf von 0xD8 darf kein "verhindert" ausloesen
            self.assertEqual(r.step(kuerzlich_gejagt=True), [])

    def test_prevented_hunt(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(kuerzlich_gejagt=True), [])          # Versuch erkannt
        for _ in range(3):                                            # 0,5 / 1,0 / 1,5 s
            self.assertEqual(r.step(kuerzlich_gejagt=True), [])
        self.assertEqual(r.step(kuerzlich_gejagt=True), ["jagd_verhindert"])  # nach 2 s
        self.assertEqual(r.step(kuerzlich_gejagt=True), [])

    def test_attempt_then_late_hunt_is_a_hunt(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        r.step(kuerzlich_gejagt=True)
        self.assertEqual(r.step(jagt=True, kuerzlich_gejagt=True), ["jagd_start"])
        for _ in range(6):
            self.assertNotIn("jagd_verhindert", r.step(jagt=True, kuerzlich_gejagt=True))

    def test_sanity_thresholds_once_per_round(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(sanity=49), ["sanity_50"])
        self.assertEqual(r.step(sanity=55), [])
        self.assertEqual(r.step(sanity=48), [])
        self.assertEqual(r.step(sanity=20), ["sanity_25"])
        r.step(phase="Lobby")
        self.assertEqual(r.step(sanity=40), ["runde_start", "sanity_50"])

    def test_death(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(tot=True), ["tot"])
        self.assertEqual(r.step(tot=True), [])

    def test_room_change_needs_stable_room(self):
        r = Runner(); r.step(phase="Lobby"); r.step()
        self.assertEqual(r.step(geisterraum="Hallway"), [])
        self.assertEqual(r.step(geisterraum="Kitchen"), [])      # flackert: neu zaehlen
        out = []
        for _ in range(8):
            out += r.step(geisterraum="Kitchen")
        self.assertEqual(out, ["geist_raumwechsel"])

    def test_events_never_contain_ghost_type(self):
        for typ, text in ps.EVENT_TEXT.items():
            for g in GHOSTS:
                self.assertNotIn(g, text.format(raum="X"), f"{typ} verraet {g}")
        r = Runner(); r.step(phase="Lobby")
        evs = r.d.update(reading(), 99) + r.d.update(reading(jagt=True, tot=True, sanity=10), 100)
        for e in evs:
            for g in GHOSTS:
                self.assertNotIn(g, json.dumps(e, ensure_ascii=False))


class StateTest(unittest.TestCase):
    def test_hint_mode_hides_type(self):
        st = ps.build_state(reading(), "hinweise")
        self.assertIsNone(st["geist"])
        self.assertIsNone(st["geist_zweittyp"])
        self.assertEqual(st["lieblingsraum"], "Cooler Room")
        self.assertNotIn("Kormos", json.dumps(st, ensure_ascii=False))

    def test_all_mode_shows_type(self):
        self.assertEqual(ps.build_state(reading(), "alles")["geist"], "Kormos")

    def test_locked_when_not_solo(self):
        st = ps.build_state(reading(spieler=2), "alles", gesperrt=True)
        self.assertEqual(st["phase"], "gesperrt (nicht solo)")
        for key in ("geist", "lieblingsraum", "sanity", "jagt", "geisterraum"):
            self.assertIsNone(st[key])

    def test_missing_fields_are_null(self):
        st = ps.build_state(None, "hinweise", phase="Spiel aus")
        self.assertIsNone(st["sanity"])
        self.assertEqual(st["phase"], "Spiel aus")

    def test_atomic_write_and_append(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            ps.write_state(ps.build_state(reading(), "hinweise"), path)
            self.assertEqual(json.load(open(path, encoding="utf-8"))["spieler"], 1)
            self.assertFalse(os.path.exists(path + ".tmp"))
            ev = os.path.join(d, "e.jsonl")
            ps.append_events([ps.event("tot", 1.0), ps.event("jagd_start", 2.0)], ev)
            lines = open(ev, encoding="utf-8").read().splitlines()
            self.assertEqual([json.loads(x)["typ"] for x in lines], ["tot", "jagd_start"])


class FakeReader:
    """Nachgestellter Speicher fuer das Journal."""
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
        self.assertEqual(j, {"gefunden": ["EMF", "DOTS"], "ausgeschlossen": ["UV"],
                             "offen": ["Kalt", "Orb", "Buch", "SB"], "moegliche_geister": 5})
        self.assertEqual(problems, [])

    def test_wrong_layout_gives_nothing(self):
        for states in ([0, 0, 7, 0, 0, 0, 0], [0, 0, 0]):
            j, problems = self.poll(states)
            self.assertIsNone(j)
            self.assertEqual(len(problems), 1)

    def test_state_file(self):
        j = {"gefunden": ["EMF"], "ausgeschlossen": [], "offen": [], "moegliche_geister": 13}
        self.assertEqual(ps.build_state(reading(journal=j), "hinweise")["journal"], j)
        self.assertIsNone(ps.build_state(reading(journal=j), "hinweise", gesperrt=True)["journal"])

if __name__ == "__main__":
    unittest.main()
