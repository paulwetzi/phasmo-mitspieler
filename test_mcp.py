"""Tests for the MCP server: protocol over stdio and spoiler protection.

Run: python -m unittest test_mcp -v
"""

import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "phasmo_mcp.py")


def now(offset=0):
    return (dt.datetime.now() - dt.timedelta(seconds=offset)).isoformat(timespec="seconds")


class McpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        state = {"time": now(), "mode": "all", "phase": "Contract", "players": 1, "sanity": 64,
                 "hunting": False, "ghost_type": "Kormos", "ghost_secondary_type": None, "favourite_room": "Cooler Room",
                 "version": {"build": "x"}}
        with open(os.path.join(d, "phasmo-state.json"), "w", encoding="utf-8") as f:
            json.dump(state, f)
        with open(os.path.join(d, "phasmo-events.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"time": now(1000), "type": "round_start", "text": "old"}) + "\n")
            f.write(json.dumps({"time": now(30), "type": "hunt_start", "text": "Hunt! Hide!"}) + "\n")
            f.write(json.dumps({"time": now(20), "type": "hunt_end", "text": "The hunt is over."}) + "\n")
        with open(os.path.join(d, "rounds.log"), "w", encoding="utf-8") as f:
            f.write("2026-12-15 12:57  Type=Kormos  Name=Eric Barber  Room=Cooler Room\n")
        env = dict(os.environ, PHASMO_DIR=d)
        self.p = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  env=env)
        self.next_id = 0

    def tearDown(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)
        self.p.stdout.close()
        self.tmp.cleanup()

    def rpc(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            self.next_id += 1
            msg["id"] = self.next_id
        self.p.stdin.write((json.dumps(msg) + "\n").encode())
        self.p.stdin.flush()
        if notify:
            return None
        return json.loads(self.p.stdout.readline())

    def call(self, name, args=None):
        r = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        return json.loads(r["result"]["content"][0]["text"])

    def test_handshake_and_tools(self):
        r = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "test", "version": "1"}})
        self.assertEqual(r["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", r["result"]["capabilities"])
        self.rpc("notifications/initialized", notify=True)
        names = [t["name"] for t in self.rpc("tools/list")["result"]["tools"]]
        self.assertEqual(names, ["phasmo_status", "phasmo_events", "phasmo_ghost_secret", "phasmo_result", "phasmo_knowledge"])
        self.assertIn("NEVER", r["result"]["instructions"])
        self.assertLess(len(r["result"]["instructions"]), 2000)      # otherwise Claude Code cuts them
        self.assertEqual(self.rpc("ping")["result"], {})
        self.assertEqual(self.rpc("nosuchmethod")["error"]["code"], -32601)

    def test_status_never_contains_type(self):
        st = self.call("phasmo_status")
        self.assertEqual(st["sanity"], 64)
        self.assertTrue(st["reader_running"])
        self.assertNotIn("Kormos", json.dumps(st))
        self.assertNotIn("ghost_type", st)

    def test_events_window(self):
        ev = self.call("phasmo_events", {"since_seconds": 120})
        self.assertEqual([e["type"] for e in ev["events"]], ["hunt_start", "hunt_end"])

    def test_ghost_is_secret(self):
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertIn("NEVER", tools["phasmo_ghost_secret"]["description"])
        g = self.call("phasmo_ghost_secret")
        self.assertEqual(g["ghost_type"], "Kormos")
        self.assertIn("SECRET", g["rule"])
        self.assertEqual(g["knowledge"]["evidence"], "Orb, Spirit Box, UV")
        self.assertEqual(g["favourite_room"], "Cooler Room")

    def test_knowledge(self):
        w = self.call("phasmo_knowledge")
        self.assertIn("| Mare |", w["overview"])
        self.assertEqual(self.call("phasmo_knowledge", {"ghost": "mare"})["ghost"]["Mare"]["evidence"], "Orb, Spirit Box, Writing")

    def result(self, ghost, chosen, found=(), out=()):
        with open(os.path.join(self.tmp.name, "phasmo-result.json"), "w", encoding="utf-8") as f:
            json.dump({"time": now(60), "ghost_type": ghost, "ghost_name": "X", "dead": False, "sanity": 5,
                       "journal": {"found": list(found), "ruled_out": list(out), "selected": chosen}}, f)
        return self.call("phasmo_result")

    def test_result_never_about_running_round(self):
        r = self.call("phasmo_result")          # only a running round, no result file yet
        self.assertIsNone(r["result"])
        self.assertNotIn("Kormos", json.dumps(r))
        r = self.result("Shade", "Shade")
        self.assertIn("warning", r)
        self.assertNotIn("Kormos", json.dumps(r))

    def test_result_compares_guess_and_evidence(self):
        e = self.result("Shade", "Aswang", ["Freezing", "Writing", "DOTS"], ["EMF"])["result"]
        self.assertFalse(e["guess_correct"])
        self.assertEqual((e["found_correctly"], e["wrongly_ticked"], e["wrongly_ruled_out"], e["not_found"]),
                         (["Freezing", "Writing"], ["DOTS"], ["EMF"], []))
        e = self.result("Shade", "Shade", ["Freezing", "Writing"])["result"]
        self.assertTrue(e["guess_correct"])
        self.assertEqual(e["not_found"], ["EMF"])
        self.assertEqual(self.result("The Mimic", "The Mimic", ["Orb"])["result"]["wrongly_ticked"], [])
        r = self.result("Shade", None)
        self.assertIsNone(r["result"]["guess_correct"])
        self.assertIn("note", r)

    def test_every_ghost_and_topic_complete(self):
        base = self.call("phasmo_knowledge")
        sys.path.insert(0, HERE)
        import phasmo_mcp as m
        from phasmo_reader import EVIDENCE, GHOST_TYPES
        rows, sets = m.cheat_rows(), m.evidence_sets()
        self.assertEqual(set(m.EVIDENCE), set(EVIDENCE))
        self.assertEqual(set(rows), set(GHOST_TYPES) - {"None"})
        self.assertEqual(set(m.ghost_details()), set(rows))
        self.assertTrue(all(m.ghost_details().values()))
        self.assertTrue(all(len(v) == 3 and v <= set(m.EVIDENCE) for v in sets.values()))
        self.assertEqual(len({frozenset(v) for v in sets.values()}), 30)      # every combination is unique
        self.assertGreater(len(base["topics"]), 10)
        for t in base["topics"]:
            self.assertTrue(self.call("phasmo_knowledge", {"topic": t})["topic"][t])
        self.assertNotIn("### Mare", base["overview"])

    def test_knowledge_by_evidence(self):
        def ask(**kw):
            return self.call("phasmo_knowledge", kw)["analysis"]
        r = ask(evidence=["Spirit Box", "Orb"], ruled_out=["DOTS", "EMF"])
        self.assertEqual(set(r["matching_ghosts"]), {"Kormos", "Mare", "Onryo"})
        self.assertEqual(r["next_evidence"]["Writing"], {"count_if_found": 1, "count_if_ruled_out": 2})
        self.assertIn("Still possible", r["mimic"])
        self.assertIn("certainly ruled out", ask(evidence=["Spirit Box", "Freezing"], ruled_out=["Orb"])["mimic"])
        # Nightmare: one piece of evidence may be hidden, but not a guaranteed one
        r = ask(evidence=["Orb"], ruled_out=["Freezing", "Spirit Box"], evidence_per_ghost=2)
        self.assertNotIn("Hantu", r["matching_ghosts"])
        self.assertIn("Mare", r["matching_ghosts"])
        self.assertIn("error", ask(evidence=["Orb"], ruled_out=["Orb"]))

    def test_knowledge_details(self):
        self.assertIn("40%", self.call("phasmo_knowledge", {"ghost": "Mare"})["ghost"]["Mare"]["details"])
        self.assertIn("The Twins", self.call("phasmo_knowledge", {"ghost": "twins"})["ghost"])
        self.assertIsNone(self.call("phasmo_knowledge", {"ghost": "Nonsense"})["ghost"])
        self.assertIn("topics", self.call("phasmo_knowledge", {"topic": "Nonsense"}))
        self.assertIn("stand still", self.call("phasmo_ghost_secret")["knowledge"]["details"])

    def test_stale_state_hint(self):
        path = os.path.join(self.tmp.name, "phasmo-state.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"time": now(60), "phase": "Contract"}, f)
        st = self.call("phasmo_status")
        self.assertFalse(st["reader_running"])
        self.assertIn("start-companion.cmd", st["note"])


if __name__ == "__main__":
    unittest.main()
