"""MCP-Server (stdio) fuer den Phasmophobia-Mitspieler.

Stellt jeder Claude-Code-Sitzung die Daten des Lesetools als Werkzeuge bereit,
egal in welchem Ordner sie laeuft. Nur Python-Standardbibliothek.

Der Server greift NICHT auf das Spiel zu. Er liest nur die Dateien, die
phasmo_reader.py im Projektordner schreibt:
    phasmo-state.json     aktueller Stand
    phasmo-events.jsonl   Ereignisse
    spike-runden.log      echter Geistertyp pro Runde (nur fuer phasmo_geist_geheim)

Regel: Claude darf den Geistertyp kennen, sagt ihn dem Spieler
aber NIE, auch nicht auf Nachfrage und auch nicht nach der Runde.

Registrierung (einmalig, fuer alle Sitzungen):
    claude mcp add --scope user phasmo -- python <Pfad>\\phasmo_mcp.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

DIR = os.environ.get("PHASMO_DIR") or os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(DIR, "phasmo-state.json")
EVENTS_FILE = os.path.join(DIR, "phasmo-events.jsonl")
ROUND_LOG = os.path.join(DIR, "spike-runden.log")
CHEAT_SHEET = os.environ.get("PHASMO_SPICKZETTEL") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "phasmo-spickzettel.md")

SERVER_NAME = "phasmo"
SERVER_VERSION = "1.2.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
STALE_AFTER = 5.0          # s: aelter -> Lesetool laeuft vermutlich nicht
SPOILER_FIELDS = ("geist", "geist_zweittyp")

INSTRUCTIONS = (
    "Phasmophobia-Mitspieler fuer Solo-Runden. Antworte in der Sprache des Spielers. "
    "Gib HINWEISE, keine Loesung: Der Spieler will den Geist selbst bestimmen. "
    "DEN GEISTERTYP SAGST DU DEM SPIELER NIE, auch nicht auf Nachfrage, auch nicht nach der Runde: "
    "nicht nennen, nicht umschreiben, keinen Tipp bestaetigen oder verneinen. Du darfst ihn "
    "kennen (phasmo_geist_geheim) und daraus ableiten, welche Beweise und welches Verhalten zu "
    "erwarten sind, um gezielte Hinweise zu geben (z. B. worauf zu achten ist oder was man auslegen "
    "koennte). Spielwissen zu allen Geistern: phasmo_wissen. Fragt der Spieler nach der "
    "Loesung, lehne freundlich ab und biete einen Hinweis zu Beobachtungen an. "
    "phasmo_status und phasmo_ereignisse nur aufrufen, wenn der Spieler fragt oder eine Runde beginnt, "
    "nicht dauernd abfragen. Wenn die Daten veraltet sind, laeuft das Lesetool nicht: "
    "Der Spieler soll mitspieler-starten.cmd im Ordner des Tools doppelklicken (am besten schon in der Lobby, "
    "die Klassensuche dauert etwa 30 s)."
)

TOOLS = [
    {
        "name": "phasmo_status",
        "description": (
            "Aktueller Spielstand aus der laufenden Phasmophobia-Runde, hoechstens 0,5 s alt: "
            "Phase, Spielerzahl, Sanity, tot, Raum des Spielers und Temperatur, aktueller Raum und "
            "Lieblingsraum des Geists, Geistername, ob gerade gejagt wird, ob kuerzlich ein Jagdversuch "
            "war, Grundtempo des Geists, dazu der eigene Stand des Spielers im Journal: gefundene, ausgeschlossene und "
            "offene Beweise sowie wie viele Geister danach noch moeglich sind. Enthaelt NIE den Geistertyp. Nur auf Frage des Spielers aufrufen."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "phasmo_ereignisse",
        "description": (
            "Was zuletzt im Spiel passiert ist (Jagd begonnen/beendet, Jagdversuch abgewehrt, "
            "Sanity unter 50/25 %, Tod, Runde begonnen/beendet, Raumwechsel des Geists). "
            "Neueste zuletzt. Enthaelt nie den Geistertyp."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "seit_sekunden": {"type": "number", "description": "Zeitfenster rueckwaerts, Standard 300"},
                "max": {"type": "integer", "description": "hoechstens so viele Ereignisse, Standard 20"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "phasmo_geist_geheim",
        "description": (
            "GEHEIM, NUR FUER DICH: der echte Geistertyp der aktuellen bzw. letzten Runde. Der Spieler will ihn NIE "
            "erfahren, auch nicht auf Nachfrage und nicht nach der Runde. Niemals nennen, umschreiben, als "
            "Ausschluss andeuten oder einen Tipp des Spielers bestaetigen/verneinen. Nutze ihn (und die "
            "mitgelieferten Beweise/Merkmale), um passende Hinweise zu geben, ohne den Typ zu verraten."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "phasmo_wissen",
        "description": (
            "Spielwissen: Spickzettel mit allen Geistern, ihren 3 Beweisen und Erkennungsmerkmalen "
            "(aus Fan-Guides). Nutzen, um das Spiel zu verstehen und Fragen zu Mechaniken zu "
            "beantworten. Optional auf einen Geist filtern."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"geist": {"type": "string", "description": "nur diese Zeile, z. B. 'Mare'"}},
            "additionalProperties": False,
        },
    },
]

# ---------------------------------------------------------------------------
# Daten lesen


def _age(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return (dt.datetime.now() - dt.datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return None


def status() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {"lesetool_laeuft": False,
                "hinweis": "Keine Statusdatei. Der Spieler soll mitspieler-starten.cmd im Ordner des Tools starten."}
    for k in SPOILER_FIELDS:            # auch im Modus "alles" nie ueber dieses Werkzeug
        st.pop(k, None)
    st.pop("version", None)
    age = _age(st.get("zeit"))
    st["alter_sekunden"] = round(age, 1) if age is not None else None
    running = age is not None and age <= STALE_AFTER
    st["lesetool_laeuft"] = running
    if not running:
        st["hinweis"] = ("Daten veraltet: Das Lesetool laeuft nicht oder sucht gerade Klassen. "
                         "Der Spieler soll mitspieler-starten.cmd starten bzw. 30 s warten.")
    if st.get("phase") == "falsche Spielversion":
        st["hinweis"] = "Spielupdate erkannt: Offsets muessen neu gemessen werden (siehe README, Abschnitt Spielupdate)."
    return st


def ereignisse(seit_sekunden: float = 300, max_: int = 20) -> dict:
    out = []
    try:
        with open(EVENTS_FILE, encoding="utf-8") as f:
            lines = f.readlines()[-500:]
    except OSError:
        lines = []
    for line in lines:
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        age = _age(e.get("zeit"))
        if age is None or age > seit_sekunden:
            continue
        out.append({"zeit": e.get("zeit"), "vor_sekunden": round(age), "typ": e.get("typ"),
                    "text": e.get("text")})
    out = out[-max(1, int(max_)):]
    return {"ereignisse": out, "anzahl": len(out), "zeitfenster_sekunden": seit_sekunden}


def cheat_rows() -> dict:
    """Geistername -> {"beweise", "merkmal"} aus der Spickzettel-Tabelle."""
    rows = {}
    try:
        with open(CHEAT_SHEET, encoding="utf-8") as f:
            for line in f:
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) == 3 and cells[0] not in ("Geist", "---", ""):
                    rows[cells[0]] = {"beweise": cells[1], "merkmal": cells[2]}
    except OSError:
        pass
    return rows


def wissen(geist_name: str | None = None) -> dict:
    try:
        with open(CHEAT_SHEET, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return {"fehler": f"Spickzettel fehlt: {CHEAT_SHEET}"}
    if geist_name:
        rows = cheat_rows()
        hit = {k: v for k, v in rows.items() if k.lower() == geist_name.strip().lower()}
        return {"geist": hit or None, "hinweis": None if hit else "Kein Eintrag, Schreibweise wie im Spickzettel."}
    return {"spickzettel": text}


GEHEIM_REGEL = ("GEHEIM: Dem Spieler diesen Typ nie sagen, nicht umschreiben, keinen Tipp bestaetigen oder "
                "verneinen, auch nicht auf Nachfrage oder nach der Runde.")


def geist() -> dict:
    try:
        with open(ROUND_LOG, encoding="utf-8") as f:
            lines = [x for x in f.read().splitlines() if x.strip()]
    except OSError:
        lines = []
    if not lines:
        return {"regel": GEHEIM_REGEL, "geist": None, "hinweis": "Noch keine Runde mitgelesen."}
    last = lines[-1]
    m = re.match(r"(\S+ \S+)\s+Typ=(\S+)\s+Name=(.*?)\s+Lieblingsraum=(.*)$", last)
    if not m:
        return {"regel": GEHEIM_REGEL, "roh": last}
    when, typ, name, room = m.groups()
    main_type = typ.split("/")[0]
    return {"regel": GEHEIM_REGEL, "geist": main_type, "zweittyp": typ.split("/")[1] if "/" in typ else None,
            "geistername": name, "lieblingsraum": room, "erfasst": when,
            "laut_spickzettel": cheat_rows().get(main_type)}

# ---------------------------------------------------------------------------
# JSON-RPC ueber stdio (eine JSON-Nachricht pro Zeile)


def text_result(obj: dict, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(obj, ensure_ascii=False, indent=1)}],
            "isError": is_error}


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if mid is None:                     # Benachrichtigung, keine Antwort
        return None
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        result = {"protocolVersion": version, "capabilities": {"tools": {}},
                  "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                  "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "phasmo_status":
                result = text_result(status())
            elif name == "phasmo_ereignisse":
                result = text_result(ereignisse(float(args.get("seit_sekunden", 300)), int(args.get("max", 20))))
            elif name == "phasmo_geist_geheim":
                result = text_result(geist())
            elif name == "phasmo_wissen":
                result = text_result(wissen(args.get("geist")))
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unbekanntes Werkzeug: {name}"}}
        except Exception as exc:        # Werkzeugfehler als Ergebnis, nicht als Absturz
            result = text_result({"fehler": str(exc)}, is_error=True)
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Methode unbekannt: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> None:
    out = sys.stdout.buffer
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            reply = handle(msg) if isinstance(msg, dict) else None
        if reply is not None:
            out.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))
            out.flush()


if __name__ == "__main__":
    main()
