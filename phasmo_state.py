"""Statusdatei und Ereignisse fuer den Mitspieler.

Reine Logik ohne Zugriff auf das Spiel: bekommt die gelesenen Werte als dict
vom Lesetool, baut daraus phasmo-state.json und erkennt Ereignisse
(Jagd, Sanity-Schwellen, Tod, Runde) fuer phasmo-events.jsonl.

Der Geistertyp steht NUR im Modus "alles" in der Statusdatei und NIE in einem
Ereignis. Ereignistexte sind fertige deutsche Saetze, die die Sprachsitzung
vorlesen kann.
"""

from __future__ import annotations

import datetime as dt
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "phasmo-state.json")
EVENTS_FILE = os.path.join(HERE, "phasmo-events.jsonl")

MODES = ("hinweise", "alles")
TYPE_FIELDS = ("geist", "geist_zweittyp")      # nur im Modus "alles"

EVENT_TEXT = {
    "runde_start": "Runde läuft. Ich lese mit.",
    "runde_ende": "Runde vorbei.",
    "jagd_start": "Jagd! Versteck dich!",
    "jagd_ende": "Jagd vorbei.",
    "jagd_verhindert": "Der Geist wollte jagen, wurde aber gestoppt.",
    "sanity_50": "Deine Sanity ist unter fünfzig Prozent.",
    "sanity_25": "Deine Sanity ist unter fünfundzwanzig Prozent.",
    "tot": "Du bist tot.",
    "geist_raumwechsel": "Der Geist ist jetzt in: {raum}.",
}

PREVENTED_WINDOW = 2.0   # s: Jagdversuch ohne Jagd so lange -> "verhindert"
ROOM_STABLE = 3.0        # s: neuer Geisterraum muss so lange gleich bleiben


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def build_state(s: dict | None, modus: str, *, gesperrt: bool = False, problems=(),
                version: dict | None = None, phase: str | None = None) -> dict:
    """Statusdatei-Inhalt. Nicht verfuegbare Felder sind None (-> null)."""
    assert modus in MODES
    out = {
        "zeit": now_iso(), "modus": modus, "gesperrt": gesperrt,
        "phase": phase, "spieler": None, "sanity": None, "tot": None,
        "spielerraum": None, "temperatur": None,
        "geisterraum": None, "lieblingsraum": None, "geist_name": None,
        "jagt": None, "jagdversuch_kuerzlich": None, "tempo": None,
        "journal": None,
        "geist": None, "geist_zweittyp": None,
        "version": version, "probleme": list(problems),
    }
    if s is None:
        return out
    out["spieler"] = s.get("spieler")
    if gesperrt:                                   # mehr als 1 Spieler: nichts preisgeben
        out["phase"] = "gesperrt (nicht solo)"
        return out
    out["phase"] = s.get("phase")
    for key in ("sanity", "tot", "spielerraum", "temperatur", "geisterraum",
                "lieblingsraum", "geist_name", "jagt", "tempo", "journal"):
        out[key] = s.get(key)
    out["jagdversuch_kuerzlich"] = s.get("kuerzlich_gejagt")
    if modus == "alles":
        for key in TYPE_FIELDS:
            out[key] = s.get(key)
    return out


def write_state(state: dict, path: str = STATE_FILE) -> None:
    """Atomar schreiben, damit ein Leser nie eine halbe Datei sieht."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def append_events(events: list[dict], path: str = EVENTS_FILE) -> None:
    if not events:
        return
    with open(path, "a", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def event(typ: str, t: float, **data) -> dict:
    text = EVENT_TEXT[typ].format(**data)
    return {"zeit": now_iso(), "t": round(t, 2), "typ": typ, "text": text, **data}


class EventDetector:
    """Vergleicht aufeinanderfolgende Lesungen und meldet Aenderungen."""

    def __init__(self):
        self.prev: dict = {}
        self.sanity_fired: set[int] = set()
        self.pending_attempt: float | None = None
        self.room_candidate: tuple[str, float] | None = None
        self.announced_room: str | None = None

    def update(self, s: dict, t: float) -> list[dict]:
        out: list[dict] = []
        p = self.prev
        in_round = s.get("phase") == "Auftrag"
        was_round = p.get("phase") == "Auftrag"

        if in_round and not was_round:
            self.sanity_fired.clear()
            self.pending_attempt = None
            self.room_candidate = None
            self.announced_room = s.get("geisterraum")
            out.append(event("runde_start", t))
        if was_round and not in_round:
            out.append(event("runde_ende", t))

        if in_round:
            hunt, prev_hunt = s.get("jagt"), p.get("jagt") if was_round else None
            attempt, prev_attempt = s.get("kuerzlich_gejagt"), p.get("kuerzlich_gejagt") if was_round else None
            if hunt and not prev_hunt:
                self.pending_attempt = None
                out.append(event("jagd_start", t))
            if prev_hunt and hunt is False:
                out.append(event("jagd_ende", t))
            if attempt and not prev_attempt and not hunt:
                self.pending_attempt = t
            if self.pending_attempt is not None:
                if hunt:
                    self.pending_attempt = None
                elif t - self.pending_attempt >= PREVENTED_WINDOW:
                    self.pending_attempt = None
                    out.append(event("jagd_verhindert", t))

            sanity = s.get("sanity")
            if sanity is not None:
                for limit in (50, 25):
                    if sanity < limit and limit not in self.sanity_fired:
                        self.sanity_fired.add(limit)
                        out.append(event(f"sanity_{limit}", t, sanity=sanity))

            room = s.get("geisterraum")
            if room and room != self.announced_room:
                if self.room_candidate is None or self.room_candidate[0] != room:
                    self.room_candidate = (room, t)
                elif t - self.room_candidate[1] >= ROOM_STABLE:
                    self.announced_room = room
                    self.room_candidate = None
                    out.append(event("geist_raumwechsel", t, raum=room))
            elif room == self.announced_room:
                self.room_candidate = None

        if s.get("tot") and p.get("tot") is False:
            out.append(event("tot", t))

        self.prev = dict(s)
        return out
