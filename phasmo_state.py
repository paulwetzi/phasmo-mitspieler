"""State file and events for the companion.

Pure logic without access to the game: gets the values as a dict from the reader,
builds phasmo-state.json from them and detects events (hunt, sanity thresholds,
death, round) for phasmo-events.jsonl.

The ghost type is ONLY in the state file in mode "all" and NEVER in an event.
Event texts are complete sentences that a voice session can read out.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "phasmo-state.json")
EVENTS_FILE = os.path.join(HERE, "phasmo-events.jsonl")
RESULT_FILE = os.path.join(HERE, "phasmo-result.json")   # last FINISHED round, with the ghost type

MODES = ("hints", "all")
TYPE_FIELDS = ("ghost_type", "ghost_secondary_type")      # only in mode "all"

EVENT_TEXT = {
    "round_start": "The round has started. I am reading along.",
    "round_end": "The round is over.",
    "result": "The result of the round is in.",
    "hunt_start": "Hunt! Hide!",
    "hunt_end": "The hunt is over.",
    "hunt_prevented": "The ghost tried to hunt but was stopped.",
    "sanity_50": "Your sanity is below fifty percent.",
    "sanity_25": "Your sanity is below twenty-five percent.",
    "death": "You are dead.",
    "ghost_room_change": "The ghost is now in: {room}.",
}

WRITE_TRIES = 30
PREVENTED_WINDOW = 2.0   # s: attempt without a hunt for this long -> "prevented"
ROUND_OVER = 4.0         # s: the round must be gone this long before it is revealed
ROOM_STABLE = 3.0        # s: a new ghost room must stay the same for this long


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def build_state(s: dict | None, mode: str, *, locked: bool = False, problems=(),
                version: dict | None = None, phase: str | None = None) -> dict:
    """Content of the state file. Unavailable fields are None (-> null)."""
    assert mode in MODES
    out = {
        "time": now_iso(), "mode": mode, "locked": locked,
        "phase": phase, "players": None, "sanity": None, "dead": None,
        "player_room": None, "temperature": None,
        "ghost_room": None, "favourite_room": None, "ghost_name": None,
        "hunting": None, "recent_hunt_attempt": None, "speed": None,
        "journal": None,
        "ghost_type": None, "ghost_secondary_type": None,
        "version": version, "problems": list(problems),
    }
    if s is None:
        return out
    out["players"] = s.get("players")
    if locked:                                   # more than 1 player: reveal nothing
        out["phase"] = "Locked (not solo)"
        return out
    out["phase"] = s.get("phase")
    for key in ("sanity", "dead", "player_room", "temperature", "ghost_room",
                "favourite_room", "ghost_name", "hunting", "speed", "journal"):
        out[key] = s.get(key)
    out["recent_hunt_attempt"] = s.get("hunted_recently")
    if mode == "all":
        for key in TYPE_FIELDS:
            out[key] = s.get(key)
    return out


def write_state(state: dict, path: str = STATE_FILE) -> bool:
    """Write atomically so a reader never sees half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    for _ in range(WRITE_TRIES):
        try:
            os.replace(tmp, path)
            return True
        except PermissionError:    # Windows: a reader has the file open right now
            time.sleep(0.01)
    return False                   # the next reading follows in 0.5 s


def append_events(events: list[dict], path: str = EVENTS_FILE) -> None:
    if not events:
        return
    with open(path, "a", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def event(kind: str, t: float, **data) -> dict:
    text = EVENT_TEXT[kind].format(**data)
    return {"time": now_iso(), "t": round(t, 2), "type": kind, "text": text, **data}


class RoundResult:
    """Remembers the running round and hands it out exactly once when it is certainly over.

    Nothing ever comes out during the round. A short dropout while reading does not
    reveal anything, because the round has to be gone for ROUND_OVER seconds.
    """

    def __init__(self):
        self.last: dict | None = None
        self.gone_since: float | None = None

    def update(self, s: dict, t: float) -> dict | None:
        if s.get("phase") == "Contract":
            self.gone_since = None
            if s.get("ghost_type"):
                self.last = dict(s)
            return None
        if self.last is None:
            return None
        if self.gone_since is None:
            self.gone_since = t
        if t - self.gone_since < ROUND_OVER:
            return None
        s, self.last, self.gone_since = self.last, None, None
        return {"time": now_iso(), "ghost_type": s["ghost_type"], "ghost_name": s.get("ghost_name"),
                "dead": s.get("dead"), "sanity": s.get("sanity"), "journal": s.get("journal")}


class EventDetector:
    """Compares consecutive readings and reports changes."""

    def __init__(self):
        self.prev: dict = {}
        self.sanity_fired: set[int] = set()
        self.pending_attempt: float | None = None
        self.room_candidate: tuple[str, float] | None = None
        self.announced_room: str | None = None

    def update(self, s: dict, t: float) -> list[dict]:
        out: list[dict] = []
        p = self.prev
        in_round = s.get("phase") == "Contract"
        was_round = p.get("phase") == "Contract"

        if in_round and not was_round:
            self.sanity_fired.clear()
            self.pending_attempt = None
            self.room_candidate = None
            self.announced_room = s.get("ghost_room")
            out.append(event("round_start", t))
        if was_round and not in_round:
            out.append(event("round_end", t))

        if in_round:
            hunt, prev_hunt = s.get("hunting"), p.get("hunting") if was_round else None
            attempt, prev_attempt = s.get("hunted_recently"), p.get("hunted_recently") if was_round else None
            if hunt and not prev_hunt:
                self.pending_attempt = None
                out.append(event("hunt_start", t))
            if prev_hunt and hunt is False:
                out.append(event("hunt_end", t))
            if attempt and not prev_attempt and not hunt:
                self.pending_attempt = t
            if self.pending_attempt is not None:
                if hunt:
                    self.pending_attempt = None
                elif t - self.pending_attempt >= PREVENTED_WINDOW:
                    self.pending_attempt = None
                    out.append(event("hunt_prevented", t))

            sanity = s.get("sanity")
            if sanity is not None:
                for limit in (50, 25):
                    if sanity < limit and limit not in self.sanity_fired:
                        self.sanity_fired.add(limit)
                        out.append(event(f"sanity_{limit}", t, sanity=sanity))

            room = s.get("ghost_room")
            if room and room != self.announced_room:
                if self.room_candidate is None or self.room_candidate[0] != room:
                    self.room_candidate = (room, t)
                elif t - self.room_candidate[1] >= ROOM_STABLE:
                    self.announced_room = room
                    self.room_candidate = None
                    out.append(event("ghost_room_change", t, room=room))
            elif room == self.announced_room:
                self.room_candidate = None

        if s.get("dead") and p.get("dead") is False:
            out.append(event("death", t))

        self.prev = dict(s)
        return out
