"""MCP server (stdio) for the Phasmophobia companion.

SPDX-License-Identifier: GPL-3.0-or-later

Offers the reader's data as tools to every Claude Code session, no matter which
folder it runs in. Python standard library only.

The server does NOT touch the game. It only reads files in the project folder:
    phasmo-state.json     current state (written by phasmo_reader.py)
    phasmo-events.jsonl   events (written by phasmo_reader.py)
    rounds.log            real ghost type per round (only for phasmo_ghost_secret)
    phasmo-knowledge.md   game knowledge

Rule: Claude may know the ghost type but NEVER tells the player, not even when
asked and not after the round.

Register once for all sessions:
    claude mcp add --scope user phasmo -- python <path>\\phasmo_mcp.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time

DIR = os.environ.get("PHASMO_DIR") or os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(DIR, "phasmo-state.json")
EVENTS_FILE = os.path.join(DIR, "phasmo-events.jsonl")
RESULT_FILE = os.path.join(DIR, "phasmo-result.json")
ROUND_LOG = os.path.join(DIR, "rounds.log")
KNOWLEDGE_FILE = os.environ.get("PHASMO_KNOWLEDGE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "phasmo-knowledge.md")

SERVER_NAME = "phasmo"
SERVER_VERSION = "1.5.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
STALE_AFTER = 5.0          # s: older -> the reader is probably not running
SPOILER_FIELDS = ("ghost_type", "ghost_secondary_type")
EVIDENCE = ("EMF", "DOTS", "UV", "Freezing", "Orb", "Writing", "Spirit Box")
# Never hidden on Nightmare/Insanity (wiki, page Evidence)
GUARANTEED = {"Deogen": "Spirit Box", "Moroi": "Spirit Box", "Goryo": "DOTS", "Hantu": "Freezing", "Obake": "UV"}
ALIASES = {"mimic": "the mimic", "twins": "the twins"}

COMPANION_CMD = '"{}" "{}"'.format(*(p.replace("\\", "/") for p in (
    sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "phasmo_companion.py"))))

INSTRUCTIONS = (
    "Phasmophobia companion for solo rounds. Answer in the player's language. "
    "Give HINTS, not the solution: the player wants to identify the ghost. "
    "WHILE THE ROUND IS RUNNING, NEVER TELL THE PLAYER THE GHOST TYPE, not even when asked or when they are "
    "dead: do not name or paraphrase it, do not confirm or deny a guess. You may know it "
    "(phasmo_ghost_secret) to give fitting hints. If asked for the solution, decline kindly and offer a hint. "
    "AFTER THE ROUND reveal it, but only with what phasmo_result returns: was the guess right, which "
    "evidence was wrong or missing. Casual, two or three sentences, no blame. "
    "Look up mechanics with phasmo_knowledge (ghost, topic or evidence) instead of using memory. "
    "GIVE TIPS ON YOUR OWN: as soon as the player plays or wants to play, start the Monitor tool once "
    "(load it via ToolSearch if needed) with timeout_ms 1800000 and the command " + COMPANION_CMD + " . "
    "Each line is an occasion with status and an instruction (do). Reply with one or two short spoken "
    "sentences, no lists, no further tools if the status is enough. If the monitor expires while the "
    "player is still playing, restart it silently. If they want quiet, end it with TaskStop; for more or "
    "fewer tips add --gap SECONDS (default 150). Base tips only on visible observations and the journal. Do "
    "not steer so narrowly that the type follows, and never say whether a mark is right or wrong. "
    "Without a Monitor tool, call phasmo_status only when asked or when a round starts. "
    "If the data is stale the reader is not running: the player should start start-companion.cmd."
)

TOOLS = [
    {
        "name": "phasmo_status",
        "description": (
            "Current state of the running Phasmophobia round, at most 0.5 s old: phase, number of players, "
            "sanity, dead, the player's room and its temperature, the ghost's current and favourite room, ghost "
            "name, whether it is hunting, recent hunt attempt, base speed, and the player's own journal: found, "
            "ruled out and open evidence and how many ghosts are still possible. NEVER contains the ghost type."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "phasmo_events",
        "description": (
            "What happened recently (hunt started/ended, hunt attempt stopped, sanity below 50/25%, death, "
            "round started/ended, ghost changed rooms). Newest last. Never contains the ghost type."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "since_seconds": {"type": "number", "description": "look back this many seconds, default 300"},
                "max": {"type": "integer", "description": "at most this many events, default 20"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "phasmo_ghost_secret",
        "description": (
            "SECRET, FOR YOU ONLY: the real ghost type of the current or last round. While the round is running "
            "NEVER name or paraphrase it, hint at it by exclusion, or confirm/deny a guess, not even when "
            "asked. Use it and the details to give fitting hints. To reveal it after the round: phasmo_result."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "phasmo_result",
        "description": (
            "Result of the last FINISHED round, the player may hear this: ghost type, what they selected in "
            "the journal, whether that was right, and which evidence was right, wrong, wrongly ruled out or not "
            "found. Never returns anything about a running round."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "phasmo_knowledge",
        "description": (
            "Game knowledge (Phasmophobia Wiki and patch notes). Without arguments: evidence table of all 30 "
            "ghosts and the list of topics. With ghost: hunt threshold, speed, traits, tests, exclusions and "
            "mix-ups. With topic: mechanics (hunts, speed, sanity, protective equipment ...). With "
            "evidence/ruled_out: which ghosts still fit and what the next evidence would tell. "
            "Contains nothing about the running round."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "ghost": {"type": "string", "description": "e.g. 'Mare'"},
                "topic": {"type": "string", "description": "e.g. 'Hunts', 'Speed', 'Mix-ups'"},
                "evidence": {"type": "array", "items": {"type": "string", "enum": list(EVIDENCE)},
                            "description": "evidence found"},
                "ruled_out": {"type": "array", "items": {"type": "string", "enum": list(EVIDENCE)},
                                   "description": "evidence ruled out"},
                "evidence_per_ghost": {"type": "integer", "minimum": 0, "maximum": 3,
                                      "description": "3 up to Professional (default), 2 Nightmare, 1 Insanity"},
            },
            "additionalProperties": False,
        },
    },
]

# ---------------------------------------------------------------------------
# Read data


def _age(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return (dt.datetime.now() - dt.datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return None


def _load(path: str) -> dict | None:
    for _ in range(10):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:         # Windows: the file is being replaced right now
            time.sleep(0.02)
        except (OSError, json.JSONDecodeError):
            return None
    return None


def status() -> dict:
    st = _load(STATE_FILE)
    if st is None:
        return {"reader_running": False,
                "note": "No state file. The player should start start-companion.cmd in the tool's folder."}
    for k in SPOILER_FIELDS:            # never through this tool, not even in mode "all"
        st.pop(k, None)
    st.pop("version", None)
    age = _age(st.get("time"))
    st["age_seconds"] = round(age, 1) if age is not None else None
    running = age is not None and age <= STALE_AFTER
    st["reader_running"] = running
    if not running:
        st["note"] = ("Stale data: the reader is not running or is searching for classes. "
                      "Start start-companion.cmd or wait 30 s.")
    if st.get("phase") == "Wrong game version":
        st["note"] = "Game update detected: the offsets have to be measured again (see README, After a game update)."
    return st


def recent_events(since_seconds: float = 300, max_: int = 20) -> dict:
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
        age = _age(e.get("time"))
        if age is None or age > since_seconds:
            continue
        out.append({"time": e.get("time"), "seconds_ago": round(age), "type": e.get("type"),
                    "text": e.get("text")})
    out = out[-max(1, int(max_)):]
    return {"events": out, "count": len(out), "window_seconds": since_seconds}


def _sheet() -> str:
    try:
        with open(KNOWLEDGE_FILE, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def cheat_rows() -> dict:
    """Ghost name -> {"evidence", "tell"} from the evidence table."""
    rows = {}
    for line in _sheet().splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0] not in ("Ghost", "---", ""):
            rows[cells[0]] = {"evidence": cells[1], "tell": cells[2]}
    return rows


def sections(prefix: str) -> dict:
    """Heading -> text of all sections whose line starts with prefix."""
    out, name = {}, None
    for line in _sheet().splitlines():
        if line.startswith(prefix):
            name = line[len(prefix):].strip()
            out[name] = []
        elif line.startswith("#"):
            name = None
        elif name and line.strip():
            out[name].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def ghost_details() -> dict:
    return sections("### ")


def topics() -> dict:
    return sections("## Topic: ")


def evidence_sets() -> dict:
    """Ghost name -> set of its 3 real pieces of evidence (The Mimic's fake orb does not count)."""
    return {g: {e.strip() for e in r["evidence"].split("(")[0].split(",")} for g, r in cheat_rows().items()}


def _find(name: str, names) -> str | None:
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    return next((n for n in names if n.lower() == key), None)


def _fits(ghost: str, ev: set, found: set, ruled_out: set, shown: int) -> bool:
    if not found <= ev or len(found) > shown or len(ruled_out & ev) > 3 - shown:
        return False
    sure = GUARANTEED.get(ghost) if shown else None
    if sure and (sure in ruled_out or (len(found) == shown and sure not in found)):
        return False
    return True


def matching_ghosts(found, ruled_out=(), shown: int = 3) -> dict:
    """Which ghosts fit the marks, calculated like the journal, plus the special case of The Mimic."""
    found, ruled_out = set(found), set(ruled_out)
    unknown = sorted((found | ruled_out) - set(EVIDENCE))
    if unknown:
        return {"error": f"Unknown evidence: {', '.join(unknown)}. Allowed: {', '.join(EVIDENCE)}"}
    if found & ruled_out:
        return {"error": f"Found and ruled out at the same time: {', '.join(sorted(found & ruled_out))}"}
    if not 0 <= shown <= 3:
        return {"error": "evidence_per_ghost must be between 0 and 3."}
    sets = evidence_sets()

    def fit(f, r):
        return [g for g, ev in sets.items() if _fits(g, ev, f, r, shown)]

    left = fit(found, ruled_out)
    out = {"matching_ghosts": {g: cheat_rows()[g] for g in left}, "count": len(left),
           "next_evidence": {e: {"count_if_found": len(fit(found | {e}, ruled_out)),
                                    "count_if_ruled_out": len(fit(found, ruled_out | {e}))}
                                for e in EVIDENCE if e not in found | ruled_out}}
    # The Mimic always shows orbs, but the journal drops it once Orb is ticked.
    mimic = sets.get("The Mimic")
    if mimic and "Orb" in found and _fits("The Mimic", mimic, found - {"Orb"}, ruled_out, shown):
        out["mimic"] = "Still possible although the journal drops it: its orbs come on top."
    elif "The Mimic" in left and "Orb" in ruled_out:
        out["mimic"] = "If orbs are certainly ruled out, so is The Mimic, because it always shows them."
    return out


def knowledge(ghost: str | None = None, topic: str | None = None, evidence=None,
              ruled_out=None, evidence_per_ghost: int = 3) -> dict:
    text = _sheet()
    if not text:
        return {"error": f"Knowledge file is missing: {KNOWLEDGE_FILE}"}
    out = {}
    if ghost:
        rows = cheat_rows()
        hit = _find(ghost, rows)
        if hit:
            out["ghost"] = {hit: dict(rows[hit], details=ghost_details().get(hit))}
        else:
            out.update(ghost=None, note="No entry. Known: " + ", ".join(rows))
    if topic:
        all_topics = topics()
        hit = _find(topic, all_topics) or next((t for t in all_topics if topic.strip().lower() in t.lower()), None)
        if hit:
            out["topic"] = {hit: all_topics[hit]}
        else:
            out.update(topic=None, topics=list(all_topics))
    if evidence or ruled_out:
        out["analysis"] = matching_ghosts(evidence or (), ruled_out or (), evidence_per_ghost)
    if not out:
        out = {"overview": text.split("## Ghosts in detail")[0].strip(), "topics": list(topics()),
               "note": "Get details with ghost, topic or evidence."}
    return out


def round_result() -> dict:
    """Result of the last FINISHED round. The file is only written after the round has ended."""
    r = _load(RESULT_FILE)
    if not r or not r.get("ghost_type"):
        return {"result": None, "note": "No finished round recorded yet. Reveal nothing about the running round."}
    ghost, j = r["ghost_type"], r.get("journal") or {}
    real = evidence_sets().get(ghost, set())
    shown = real | {"Orb"} if ghost == "The Mimic" else real      # its orbs are really visible
    found, out_ = set(j.get("found", ())), set(j.get("ruled_out", ()))
    chosen = j.get("selected")
    age = _age(r.get("time"))
    res = {"ghost_type": ghost, "ghost_name": r.get("ghost_name"), "guessed": chosen,
           "guess_correct": chosen == ghost if chosen else None,
           "ghost_evidence": [e for e in EVIDENCE if e in shown],
           "found_correctly": [e for e in EVIDENCE if e in found & shown],
           "wrongly_ticked": [e for e in EVIDENCE if e in found - shown],
           "wrongly_ruled_out": [e for e in EVIDENCE if e in out_ & shown],
           "not_found": [e for e in EVIDENCE if e in shown - found - out_],
           "died": r.get("dead"), "minutes_ago": round(age / 60, 1) if age is not None else None}
    out = {"result": res}
    if not chosen:
        out["note"] = ("Guess not readable: nothing selected, or Spirit (same value). Ask what they guessed "
                          "instead of claiming right or wrong.")
    if status().get("phase") == "Contract":
        out["warning"] = "A new round is already running. This result is only about the previous one."
    return out


SECRET_RULE = ("SECRET while the round is running: do not tell or paraphrase this type, do not confirm or deny a "
               "guess, not even when asked. Reveal only with phasmo_result.")


def ghost_secret() -> dict:
    try:
        with open(ROUND_LOG, encoding="utf-8") as f:
            lines = [x for x in f.read().splitlines() if x.strip()]
    except OSError:
        lines = []
    if not lines:
        return {"rule": SECRET_RULE, "ghost_type": None, "note": "No round recorded yet."}
    last = lines[-1]
    m = re.match(r"(\S+ \S+)\s+Type=(.+?)\s{2,}Name=(.*?)\s{2,}Room=(.*)$", last)
    if not m:
        return {"rule": SECRET_RULE, "raw": last}
    when, kind, name, room = m.groups()
    main_type = kind.split("/")[0]
    return {"rule": SECRET_RULE, "ghost_type": main_type, "secondary_type": kind.split("/")[1] if "/" in kind else None,
            "ghost_name": name, "favourite_room": room, "recorded": when,
            "knowledge": dict(cheat_rows().get(main_type) or {}, details=ghost_details().get(main_type))}

# ---------------------------------------------------------------------------
# JSON-RPC over stdio (one JSON message per line)


def text_result(obj: dict, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(obj, ensure_ascii=False, indent=1)}],
            "isError": is_error}


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if mid is None:                     # notification, no reply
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
            elif name == "phasmo_events":
                result = text_result(recent_events(float(args.get("since_seconds", 300)), int(args.get("max", 20))))
            elif name == "phasmo_ghost_secret":
                result = text_result(ghost_secret())
            elif name == "phasmo_result":
                result = text_result(round_result())
            elif name == "phasmo_knowledge":
                result = text_result(knowledge(args.get("ghost"), args.get("topic"), args.get("evidence"),
                                            args.get("ruled_out"), int(args.get("evidence_per_ghost", 3))))
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
        except Exception as exc:        # tool errors become a result, not a crash
            result = text_result({"error": str(exc)}, is_error=True)
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Unknown method: {method}"}}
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
