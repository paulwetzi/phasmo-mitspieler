"""Tests for the companion (no game needed).

Run: python -m unittest test_companion -v
"""

import json
import os
import tempfile
import unittest
import unittest.mock

import phasmo_companion as pc


def state(found=(), out=(), **kw):
    s = {"phase": "Contract", "sanity": 80, "dead": False, "hunting": False, "age_seconds": 0.3,
         "ghost_type": "Kormos", "ghost_name": "Eric Barber",
         "journal": {"found": list(found), "ruled_out": list(out), "open": [], "possible_ghosts": 9}}
    s.update(kw)
    return s


class CompanionTest(unittest.TestCase):
    def setUp(self):
        self.b = pc.Companion(0.0, 150)
        self.b.update(state(), [], 0.0)

    def test_quiet_round_gives_regular_tips(self):
        got = [(t, r) for t in range(1, 460) if (r := self.b.update(state(), [], float(t)))]
        self.assertEqual(got, [(75, "joke"), (150, "tip"), (225, "joke"), (300, "tip"),
                               (375, "joke"), (450, "tip")])

    def test_jokes_can_be_switched_off(self):
        b = pc.Companion(0.0, 150, jokes=False)
        b.update(state(), [], 0.0)
        self.assertEqual({b.update(state(), [], float(t)) for t in range(1, 400)}, {None, "tip"})

    def test_no_joke_in_hunt_or_after_death(self):
        self.b.update(state(hunting=True), ["hunt_start"], 10.0)
        for t in range(11, 140):
            self.assertIsNone(self.b.update(state(hunting=True), [], float(t)))
        for t in range(140, 400):
            self.assertIsNone(self.b.update(state(dead=True), [], float(t)))

    def test_joke_ideas_do_not_repeat(self):
        n = len(pc.JOKE_IDEAS)
        self.assertEqual({self.b.idea() for _ in range(n)}, set(pc.JOKE_IDEAS))

    def test_lines_are_not_cut_off(self):
        long = state(["Freezing", "Writing"], ["EMF", "Spirit Box"], player_room="Upstairs Bathroom", ghost_room="Upstairs Bathroom",
                     temperature=-10.5)
        long["journal"].update(open=["DOTS", "UV", "Orb"], selected="Deildegast")
        for reason in pc.WHAT_TO_DO:
            with unittest.mock.patch.object(pc.mcp, "round_result", return_value={"note": "x", "result": {
                    "ghost_type": "Deildegast", "ghost_name": "A B", "guessed": "Poltergeist", "guess_correct": False,
                    "ghost_evidence": ["EMF"], "found_correctly": ["EMF"], "wrongly_ticked": ["Orb", "Freezing"],
                    "wrongly_ruled_out": ["DOTS"], "not_found": ["Writing"], "died": True,
                    "minutes_ago": 0.1}}):
                text = json.dumps(self.b.line(reason, long, 5999.0), ensure_ascii=False)
            self.assertLessEqual(len(text), pc.MAX_LINE, reason)

    def test_hunt_is_immediate_and_silences_tips(self):
        self.assertEqual(self.b.update(state(hunting=True), ["hunt_start"], 1.0), "hunt_start")
        self.assertIsNone(self.b.update(state(hunting=True), [], 400.0))
        self.assertEqual(self.b.update(state(), ["hunt_end"], 401.0), "hunt_end")

    def test_hunt_line_is_short(self):
        self.assertNotIn("status", self.b.line("hunt_start", state(), 1.0))

    def test_journal_waits_until_clicking_is_done(self):
        self.assertIsNone(self.b.update(state(["EMF"]), [], 20.0))
        self.assertIsNone(self.b.update(state(["EMF", "UV"]), [], 22.0))
        self.assertIsNone(self.b.update(state(["EMF", "UV"]), [], 24.0))
        self.assertEqual(self.b.update(state(["EMF", "UV"]), [], 25.0), "journal")
        self.assertIsNone(self.b.update(state(["EMF", "UV"]), [], 60.0))

    def test_room_changes_do_not_wake(self):
        self.assertIsNone(self.b.update(state(), ["ghost_room_change"], 5.0))

    def test_nothing_outside_a_round_or_after_death(self):
        self.assertIsNone(self.b.update(state(dead=True), [], 900.0))
        self.assertEqual(self.b.update(state(phase="Lobby", journal=None), ["round_end"], 901.0), None)
        self.assertEqual(self.b.update(state(phase="Lobby", journal=None), ["result"], 905.0), "result")
        self.assertIsNone(self.b.update(state(phase="Lobby", journal=None), [], 2000.0))

    def test_reader_gone_is_reported_once(self):
        self.assertEqual(self.b.update(state(age_seconds=11), [], 5.0), "reader_off")
        self.assertIsNone(self.b.update(state(age_seconds=500), [], 500.0))
        self.assertIsNone(self.b.update({"phase": "Searching classes", "age_seconds": 40}, [], 501.0))

    def test_never_contains_type(self):
        for reason in set(pc.WHAT_TO_DO) - {"result"}:      # only the result after the round names it
            self.assertNotIn("Kormos", json.dumps(self.b.line(reason, state(), 9.0), ensure_ascii=False))
        self.assertNotIn("ghost_type", pc.STATUS_FIELDS)

    def test_event_tail(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "e.jsonl")
            with open(p, "w", encoding="utf-8") as f:
                f.write('{"type": "old"}\n')
            tail = pc.EventTail(p)
            self.assertEqual(tail.new(), [])
            with open(p, "a", encoding="utf-8") as f:
                f.write('{"type": "death"}\nbroken\n{"type": "hunt')
            self.assertEqual(tail.new(), ["death"])
            with open(p, "a", encoding="utf-8") as f:
                f.write('_start"}\n')
            self.assertEqual(tail.new(), ["hunt_start"])


if __name__ == "__main__":
    unittest.main()
