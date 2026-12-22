"""Companion: wakes Claude when there is a good moment for a tip.

SPDX-License-Identifier: GPL-3.0-or-later

Made for the Monitor tool of Claude Code: every printed line is an occasion (JSON)
and starts a short turn, so the player does not have to ask. Nothing is used up
between occasions.

    python phasmo_companion.py [--gap 150] [--no-jokes]

Only reads phasmo-state.json and phasmo-events.jsonl, no access to the game.
While the round is running it NEVER prints the ghost type, not even if the reader
runs in mode "all". The result only comes after the round.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time

import phasmo_mcp as mcp

TIP_GAP = 150.0        # s of quiet after which a tip is due
MIN_GAP = 15.0         # s minimum gap for less important things
JOURNAL_SETTLE = 3.0   # s: collect marks until the player is done clicking
SEARCH_TIME = 120.0    # s: the class search may take this long without new data

URGENT = {"hunt_start", "death", "round_start", "result"}
WHAT_TO_DO = {
    "start": "Briefly say that you are following along. If a round is running: one fitting tip.",
    "round_start": "One short starting tip (find the ghost room, equipment).",
    "result": "The round is over, now you may reveal it: name the ghost, say whether the guess was right and which "
              "evidence was wrong or missing. Casual, two or three sentences.",
    "hunt_start": "Warn at once, one short sentence at most.",
    "hunt_end": "One sentence: what makes sense now (e.g. UV on doors, renew protection).",
    "hunt_prevented": "One sentence: renew protection, use the break.",
    "sanity_50": "One sentence about sanity and what it means now.",
    "sanity_25": "One sentence: hunts get more frequent, protection and hiding spot ready?",
    "death": "Brief sympathy. Do not name the ghost type yet, the result comes after the round.",
    "journal": "React to the new mark and suggest the most useful next step.",
    "tip": "One concrete next step that fits the situation and the open evidence. Do not repeat yourself.",
    "joke": "Only one short, silly sentence to lighten the mood, based on the idea. May tease the player. No tip, "
            "do not repeat yourself, no hint at the ghost type.",
    "reader_off": "Say that no data is coming in any more: start start-companion.cmd.",
}
JOKE_IDEAS = (
    "bad ghost pun", "praise the player wildly for something tiny",
    "roast the player as the worst ghost hunter ever", "the ghost gossips about the player",
    "mock the player's courage or sense of direction", "school report for the player with awful grades",
    "comment on the round like a football commentator", "absurd ghost hunter wisdom",
    "hotel review for this house", "the ghost has complained to the landlord",
    "pointless made-up statistic", "dramatic film trailer in one sentence",
    "what the ghost is putting on its to-do list", "advertising slogan for a device from the truck",
    "excuse for not coming inside with them", "weather report for the coldest room",
    "job advert for a ghost hunter", "flatmate quarrel between the player and the ghost",
)
MAX_LINE = 480         # characters: Claude Code cuts longer messages
STATUS_FIELDS = ("sanity", "dead", "player_room", "temperature", "ghost_room")


class Companion:
    """Pure logic: state and new events become at most one occasion per step."""

    def __init__(self, t: float, tip_gap: float = TIP_GAP, jokes: bool = True):
        self.tip_gap = tip_gap
        self.jokes = jokes
        self.ideas: list[str] = []
        self.last_joke = t
        self.last_said = t
        self.round_start: float | None = None
        self.last_evidence = t
        self.journal = None
        self.journal_changed: float | None = None
        self.was_stale = False

    @staticmethod
    def marks(state: dict):
        j = state.get("journal")
        return (tuple(j["found"]), tuple(j["ruled_out"])) if j else None

    def update(self, state: dict, events: list[str], t: float) -> str | None:
        in_round = state.get("phase") == "Contract"
        if "round_start" in events or (in_round and self.round_start is None):
            self.round_start = self.last_evidence = t
            self.journal, self.journal_changed = self.marks(state), None
        if not in_round:
            self.round_start = None

        marks = self.marks(state) if in_round else None
        if marks is not None and marks != self.journal:
            self.journal, self.journal_changed = marks, t
            self.last_evidence = t

        reason = self._reason(state, events, t, in_round)
        if reason == "joke":              # does not delay the next tip
            self.last_joke = t
        elif reason:
            self.last_said = t
            if reason == "journal":
                self.journal_changed = None
        return reason

    def _reason(self, state, events, t, in_round) -> str | None:
        age = state.get("age_seconds")
        limit = SEARCH_TIME if state.get("phase") == "Searching classes" else 10
        stale = state.get("phase") != "Game not running" and (age is None or age > limit)
        if stale:
            first, self.was_stale = not self.was_stale, True
            return "reader_off" if first else None
        self.was_stale = False
        for e in events:
            if e in URGENT:
                return e
        if not in_round or state.get("hunting") or state.get("dead"):
            return None
        for e in events:
            if e in WHAT_TO_DO:
                return e
        quiet = t - self.last_said
        if self.journal_changed is not None:
            settled = t - self.journal_changed >= JOURNAL_SETTLE
            return "journal" if settled and min(quiet, t - self.last_joke) >= MIN_GAP else None
        if quiet >= self.tip_gap:
            return "tip"
        if self.jokes and quiet >= self.tip_gap / 2 and self.last_joke <= self.last_said:
            return "joke"                 # exactly one, halfway to the next tip
        return None

    def idea(self) -> str:
        if not self.ideas:                  # use all of them before shuffling again
            self.ideas = random.sample(JOKE_IDEAS, len(JOKE_IDEAS))
        return self.ideas.pop()

    def line(self, reason: str, state: dict, t: float) -> dict:
        out = {"reason": reason, "do": WHAT_TO_DO[reason]}
        if reason == "hunt_start":          # as short as possible, this is urgent
            return out
        if reason == "result":
            r = mcp.round_result()
            note = {"note": "Guess not readable, ask the player."} if "note" in r else {}
            res = {k: v for k, v in (r["result"] or {}).items() if v not in (None, [], False) or k == "guess_correct"}
            for k in ("minutes_ago", "ghost_name", "ghost_evidence"):
                res.pop(k, None)
            return dict(out, **note, result=res)
        if reason == "joke":
            return dict(out, idea=self.idea(), room=state.get("player_room"), sanity=state.get("sanity"))
        out["status"] = {k: state[k] for k in STATUS_FIELDS if state.get(k) not in (None, False)}
        if state.get("journal"):
            out["status"]["journal"] = {k: v for k, v in state["journal"].items() if v}
        if self.round_start is not None:
            out["round_minutes"] = round((t - self.round_start) / 60, 1)
            out["minutes_without_mark"] = round((t - self.last_evidence) / 60, 1)
        return out


class EventTail:
    """New lines of the events file since the last call (starts at the end of the file)."""

    def __init__(self, path: str):
        self.path = path
        self.pos = os.path.getsize(path) if os.path.exists(path) else 0

    def new(self) -> list[str]:
        try:
            if os.path.getsize(self.path) < self.pos:      # the file was recreated
                self.pos = 0
            with open(self.path, "rb") as f:
                f.seek(self.pos)
                data = f.read()
        except OSError:
            return []
        end = data.rfind(b"\n") + 1                        # half a line: next time
        self.pos += end
        out = []
        for raw in data[:end].splitlines():
            try:
                out.append(json.loads(raw)["type"])
            except (ValueError, KeyError, TypeError):
                continue
        return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Wakes Claude when there is an occasion for a tip")
    ap.add_argument("--gap", type=float, default=TIP_GAP,
                    help=f"seconds of quiet until the next tip (default {TIP_GAP:.0f})")
    ap.add_argument("--no-jokes", action="store_true", help="no funny lines in between")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    def say(reason, state, t):
        print(json.dumps(b.line(reason, state, t), ensure_ascii=False), flush=True)

    tail = EventTail(mcp.EVENTS_FILE)
    b = Companion(time.time(), max(30.0, args.gap), jokes=not args.no_jokes)
    state = mcp.status()                                   # without the ghost type
    while state.get("phase") == "Searching classes" and (state.get("age_seconds") or 0) <= SEARCH_TIME:   # Lesetool startet gerade
        time.sleep(1)
        state = mcp.status()
    b.update(state, [], time.time())
    say("start" if state.get("reader_running") else "reader_off", state, time.time())
    while True:
        time.sleep(0.5)
        state, t = mcp.status(), time.time()
        reason = b.update(state, tail.new(), t)
        if reason:
            say(reason, state, t)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
