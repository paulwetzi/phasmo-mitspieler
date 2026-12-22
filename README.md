# Phasmo Companion

A companion for solo rounds in Phasmophobia (Steam, Windows). A small program reads game values **from the outside and read-only**. Claude gets them through an MCP server and gives you **hints, not the solution**: it speaks up on its own when something happens, and you can ask things like "What should I try next?" or "Where is the ghost right now?". Once the round is over it tells you whether you were right.

## Please read first

- **Risk:** The game's rules forbid mods and similar tools. Even a read-only tool may count as cheating and lead to a ban. Whether you accept that is your decision.
- **Solo only.** With more than one player the tool outputs nothing. Please keep it that way.
- **One game version only:** Steam build **27442193** (0.21.1.0). With any other version it exits instead of showing wrong values. After an update somebody has to measure again, see [After a game update](#after-a-game-update).
- **No warranty.** This is an unofficial hobby project and not affiliated with Kinetic Games.

## What it does not do

It injects nothing, sets no hooks, does not write to memory, simulates no input, puts nothing into the game folder, does not start the game and opens no network connection. The process is only opened with `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`. `test_readonly.py` checks that.

If you use the data with Claude, it goes to Claude like any other chat content.

## Setup

You need Windows, Python 3.10 or newer (64-bit) and Phasmophobia on Steam. No further packages.

1. Download or clone this repo.
2. Register the MCP server once for Claude Code (adjust the path):
   ```powershell
   claude mcp add --scope user phasmo -- python C:\path\to\phasmo_mcp.py
   ```
3. Restart Claude Code.

## Usage

1. Start Phasmophobia and go to the solo lobby.
2. Double-click **`start-companion.cmd`**. At first the tool searches the game's memory for about 30 seconds, after that it recognises every round immediately.
3. Tell Claude that you are playing. It then gives tips on its own.

To stop, close the window or press **Ctrl+C**.

## Tips without asking

Claude Code can start `phasmo_companion.py` with its Monitor tool. The program only reads the files written by the reader and wakes Claude when there is an occasion: round start and end, hunt, prevented hunt, a new mark in your journal, sanity below 50% and 25%, death. If nothing happens for 150 seconds, a tip is due. In between it uses nothing.

- Tell Claude "more often", "less often" or "be quiet" and it adjusts (`--gap SECONDS`) or stops.
- **Jokes:** About halfway between two tips there is a silly one-liner that may tease you a bit. Never during a hunt. Say "no jokes" and Claude starts the companion with `--no-jokes`.
- During the round the companion never outputs the ghost type. After the round Claude reveals it: which ghost it was, whether your selection in the journal was right and which evidence was wrong or missing.
- If you selected nothing or Spirit, the tool cannot read your guess and Claude asks you.
- This needs a Claude Code session with the Monitor tool. Without it you can still ask.

## MCP tools

| Tool | Returns |
| --- | --- |
| `phasmo_status` | phase, sanity, death, your room and its temperature, ghost room, favourite room, ghost name, hunt, speed and the marks in your journal. **Never** the ghost type. |
| `phasmo_events` | what happened recently: hunt, prevented hunt, sanity below 50% and 25%, death, room changes, round start and end |
| `phasmo_ghost_secret` | the ghost type, for Claude only, so that the hints are right. Claude is instructed not to tell you while the round is running. |
| `phasmo_result` | the last **finished** round: the ghost, whether your guess was right, and which evidence was right, wrong or not found |
| `phasmo_knowledge` | the [game knowledge](phasmo-knowledge.md): overview, one ghost in detail, a topic (hunts, speed, sanity, mix-ups ...) or which ghosts still fit your evidence |

The MCP server does not touch the game. It only reads the files written by the reader.

**Spoilers:** `phasmo_ghost_secret`, `phasmo-result.json` and `rounds.log` contain the real type. Do not look there if you want to solve it yourself.

## Without Claude

The values are also in `phasmo-state.json` (updated every 0.5 seconds) and `phasmo-events.jsonl`. The ghost type is hidden there by default, `python phasmo_reader.py --all` shows it.

## Tested

- Ghost type correct in 5 of 5 solo rounds (version 0.21.0.1).
- Checked live on 0.21.1.0: sanity, rooms, hunt, death and all seven pieces of evidence in the journal.
- Known: one death was not detected, the cause is unknown.
- The evidence table was compared with the game's journal. Thresholds, speeds and chances come from the wiki and were not measured.

Tests without the game:

```powershell
python -m unittest test_readonly test_events test_mcp test_companion
```

## After a game update

An update can shift the offsets. To measure again:

1. Start a solo round.
2. Run `python phasmo_reader.py --once --dump --ignore-version`. Every "Offset check" line shows a pointer field that moved.
3. `offsets-dump.txt` lists the pointer fields with the class name of their target. New offsets can be read from it.
4. Compare sanity, hunt, death and journal with the game. These fields can move without the tool noticing.
5. Adjust the `OFF` table and the `EXPECTED_...` values in `phasmo_reader.py`.

## Sources and licence

The classes and offsets started from [PhasmoSDK](https://github.com/0xcds4r/PhasmoSDK) and [PhasmoHook-Rewind](https://github.com/0xcds4r/PhasmoHook-Rewind) by 0xcds4r, both GPL-3.0. The offsets were re-measured and corrected for the version named above. The sources of the game knowledge are listed in that file.

Licence: [GPL-3.0](LICENSE), or at your option any later version.
