"""Tests fuer den MCP-Server: Protokoll ueber stdio und Spoilerschutz.

Start: python -m unittest test_mcp -v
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
        state = {"zeit": now(), "modus": "alles", "phase": "Auftrag", "spieler": 1, "sanity": 64,
                 "jagt": False, "geist": "Kormos", "geist_zweittyp": None, "lieblingsraum": "Cooler Room",
                 "version": {"build": "x"}}
        with open(os.path.join(d, "phasmo-state.json"), "w", encoding="utf-8") as f:
            json.dump(state, f)
        with open(os.path.join(d, "phasmo-events.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"zeit": now(1000), "typ": "runde_start", "text": "alt"}) + "\n")
            f.write(json.dumps({"zeit": now(30), "typ": "jagd_start", "text": "Jagd! Versteck dich!"}) + "\n")
            f.write(json.dumps({"zeit": now(20), "typ": "jagd_ende", "text": "Jagd vorbei."}) + "\n")
        with open(os.path.join(d, "spike-runden.log"), "w", encoding="utf-8") as f:
            f.write("2026-12-15 12:57  Typ=Kormos  Name=Eric Barber  Lieblingsraum=Cooler Room\n")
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
        self.assertEqual(names, ["phasmo_status", "phasmo_ereignisse", "phasmo_geist_geheim", "phasmo_wissen"])
        self.assertIn("NIE", r["result"]["instructions"])
        self.assertEqual(self.rpc("ping")["result"], {})
        self.assertEqual(self.rpc("gibtsnicht")["error"]["code"], -32601)

    def test_status_never_contains_type(self):
        st = self.call("phasmo_status")
        self.assertEqual(st["sanity"], 64)
        self.assertTrue(st["lesetool_laeuft"])
        self.assertNotIn("Kormos", json.dumps(st))
        self.assertNotIn("geist", st)

    def test_events_window(self):
        ev = self.call("phasmo_ereignisse", {"seit_sekunden": 120})
        self.assertEqual([e["typ"] for e in ev["ereignisse"]], ["jagd_start", "jagd_ende"])

    def test_ghost_is_secret(self):
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertIn("NIE", tools["phasmo_geist_geheim"]["description"])
        g = self.call("phasmo_geist_geheim")
        self.assertEqual(g["geist"], "Kormos")
        self.assertIn("GEHEIM", g["regel"])
        self.assertEqual(g["laut_spickzettel"]["beweise"], "Orb, SB, UV")
        self.assertEqual(g["lieblingsraum"], "Cooler Room")

    def test_knowledge(self):
        w = self.call("phasmo_wissen")
        self.assertIn("| Mare |", w["spickzettel"])
        self.assertEqual(self.call("phasmo_wissen", {"geist": "mare"})["geist"]["Mare"]["beweise"], "Orb, SB, Buch")

    def test_stale_state_hint(self):
        path = os.path.join(self.tmp.name, "phasmo-state.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"zeit": now(60), "phase": "Auftrag"}, f)
        st = self.call("phasmo_status")
        self.assertFalse(st["lesetool_laeuft"])
        self.assertIn("mitspieler-starten.cmd", st["hinweis"])


if __name__ == "__main__":
    unittest.main()
