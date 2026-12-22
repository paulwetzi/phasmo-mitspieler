"""Phasmophobia memory reader.

SPDX-License-Identifier: GPL-3.0-or-later
Game offsets started from PhasmoSDK and PhasmoHook-Rewind by 0xcds4r (GPL-3.0),
then re-measured and corrected for build 27442193.

Reads game values from the OUTSIDE and READ-ONLY from the running process:
OpenProcess with read rights + ReadProcessMemory. No injection, no hooks,
no input, no writes. It never starts the game.

Usage:
    python phasmo_reader.py              mode "hints" (ghost type hidden)
    python phasmo_reader.py --all        also shows the ghost type (console + state file)
    python phasmo_reader.py --self-test  only checks the metadata file on disk
    python phasmo_reader.py --dump       writes a pointer map to offsets-dump.txt

The real type of every round is always written to rounds.log, so you can compare
after the round without being spoiled during it.

Every reading goes to phasmo-state.json (atomically replaced), events (hunt,
sanity, death, round) go to phasmo-events.jsonl. The logic for that lives in
phasmo_state.py. The tool exits if the game version does not match.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import os
import re
import struct
import sys
import time

import phasmo_state as ps

# ---------------------------------------------------------------------------
# Constants

PROCESS_NAME = "Phasmophobia.exe"
EXPECTED_BUILD_ID = "27442193"        # Steam build these offsets belong to
EXPECTED_GAME_VERSION = "0.21.1.0"
EXPECTED_BUILD_GUID = "a70fd24f5a0f4fc5894ed186f114d627"   # boot.config

# Read rights only. PROCESS_QUERY_INFORMATION is needed by VirtualQueryEx and
# K32GetMappedFileNameW. A test (test_readonly.py) checks exactly this value.
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
ACCESS = PROCESS_VM_READ | PROCESS_QUERY_INFORMATION

# Il2Cpp layout (Unity 6000.0.71f1, 64-bit)
CLASS_NAME = 0x10            # Il2CppClass.name (char*)
CLASS_PARENT = 0x58          # Il2CppClass.parent (verified in game: PCPlayer -> Player)
CLASS_STATIC_FIELDS = 0xB8   # Il2CppClass.static_fields
OBJ_CACHED_PTR = 0x10        # UnityEngine.Object.m_CachedPtr (0 = destroyed)
STRING_LENGTH = 0x10
STRING_CHARS = 0x14
LIST_ITEMS = 0x10
LIST_SIZE = 0x18
ARRAY_DATA = 0x20

# Game offsets based on PhasmoSDK (2026-12-05), checked in the running game against
# build 27241650 (2026-12-15) and build 27442193 / 0.21.1.0 (2026-12-21, unchanged).
# "verified" = confirmed in game, "corrected" = differs from the original source.
# Pointer fields are also checked at runtime via the class name of their target.
OFF = {
    "Network.localPlayer": 0x28,          # -> Player
    "Network.playersData": 0x38,          # -> List<PlayerSpot>
    "PlayerSpot.player": 0x38,            # -> Player
    "Player.isDead": 0x28,                # verified on both builds. +0x29/+0x2A jump to 1 about
                                          # 5 s earlier when the ghost grabs you (not used yet)
    "Player.currentRoom": 0x58,           # -> LevelRoom (corrected, SDK: 0x48)
    "Player.playerSanity": 0x98,          # -> PlayerSanity (corrected, SDK: 0x88)
    "PlayerSanity.insanity": 0x30,        # verified
    "Player.journal": 0xD0,               # -> JournalController (verified)
    "JournalController.evidenceButtons": 0x1A0,  # -> EvidenceButton[7] (verified, clicked through all 7)
    "JournalController.possibleGhosts": 0x1C8,   # -> List: ghosts still possible after the player's own marks (verified)
    "JournalController.selectedGhost": 0x1D8,    # number of the ghost the player selected, starts at 0
    "EvidenceButton.state": 0x40,         # 0 empty, 1 ticked, 2 crossed out (verified)
    "LevelRoom.roomName": 0x88,           # corrected, SDK: 0x80
    "LevelRoom.temperature": 0x90,        # corrected (Rewind: 0x88)
    "LevelController.currentGhostRoom": 0x38,  # -> LevelRoom (type verified)
    "LevelController.currentGhost": 0x40,      # -> GhostAI (verified)
    "GhostAI.ghostInfo": 0x38,            # -> GhostInfo (verified)
    "GhostAI.defaultSpeed": 0xC8,         # verified (1.7)
    "GhostAI.hasHuntedRecently": 0xD8,    # verified: true after a hunt attempt, even if a crucifix stopped it (~25-50 s)
    "GhostAI.isHunting": 0xF3,            # verified during a hunt (same as Rewind; SDK value 0xF1 stayed 0)
    "GhostAI.isHunting_sdk": 0xF1,        # for comparison, never changed
    "GhostInfo.traits": 0x28,             # embedded struct
    "GhostInfo.favouriteRoom": 0x70,      # -> LevelRoom (type verified)
}
ARRAY_LENGTH = 0x18
# Order of the buttons in the journal (read from their labels).
EVIDENCE = ["EMF", "DOTS", "UV", "Freezing", "Orb", "Writing", "Spirit Box"]
TRAITS_PRIMARY = 0x00
TRAITS_SECONDARY = 0x04
TRAITS_NAME = 0x20

# Order of the game's enum. Same spelling as in the cheat sheet.
GHOST_TYPES = [
    "Spirit", "Wraith", "Phantom", "Poltergeist", "Banshee", "Jinn", "Mare", "Revenant",
    "Shade", "Demon", "Yurei", "Oni", "Yokai", "Hantu", "Goryo", "Myling", "Onryo",
    "The Twins", "Raiju", "Obake", "The Mimic", "Moroi", "Deogen", "Thaye", "None",
    "Gallu", "Dayan", "Obambo", "Kormos", "Aswang", "Deildegast",
]

HERE = os.path.dirname(os.path.abspath(__file__))
ROUND_LOG = os.path.join(HERE, "rounds.log")
DUMP_FILE = os.path.join(HERE, "offsets-dump.txt")

# ---------------------------------------------------------------------------
# Windows API (read-only functions)

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

MEM_COMMIT = 0x1000
MEM_MAPPED = 0x40000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100
WRITABLE_PROTECT = {0x04, 0x08, 0x40, 0x80}
TH32CS_SNAPPROCESS = 0x2


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_ulonglong),
        ("AllocationBase", ctypes.c_ulonglong),
        ("AllocationProtect", wt.DWORD),
        ("PartitionId", wt.WORD),
        ("RegionSize", ctypes.c_ulonglong),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wt.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
kernel32.ReadProcessMemory.restype = wt.BOOL
kernel32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p,
                                    ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
kernel32.VirtualQueryEx.restype = ctypes.c_size_t
kernel32.K32GetMappedFileNameW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]
kernel32.K32GetMappedFileNameW.restype = wt.DWORD
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR,
                                                ctypes.POINTER(wt.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
kernel32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
kernel32.GetExitCodeProcess.restype = wt.BOOL
kernel32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
kernel32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]


def find_pid(name: str) -> int | None:
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == wt.HANDLE(-1).value:
        return None
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() == name.lower():
                return entry.th32ProcessID
            ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snap)
    return None


class Reader:
    """Read access to another process. There is no write function here."""

    def __init__(self, pid: int):
        self.handle = kernel32.OpenProcess(ACCESS, False, pid)
        if not self.handle:
            raise OSError(f"OpenProcess failed (error {ctypes.get_last_error()})")

    def close(self) -> None:
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None

    def alive(self) -> bool:
        code = wt.DWORD()
        return bool(kernel32.GetExitCodeProcess(self.handle, ctypes.byref(code))) and code.value == 259

    def image_path(self) -> str:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        kernel32.QueryFullProcessImageNameW(self.handle, 0, buf, ctypes.byref(size))
        return buf.value

    def read(self, address: int, size: int) -> bytes | None:
        if address <= 0 or size <= 0:
            return None
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        if not kernel32.ReadProcessMemory(self.handle, ctypes.c_void_p(address), buf, size,
                                          ctypes.byref(got)) or got.value != size:
            return None
        return buf.raw

    def u64(self, a: int) -> int:
        b = self.read(a, 8)
        return struct.unpack("<Q", b)[0] if b else 0

    def u32(self, a: int) -> int:
        b = self.read(a, 4)
        return struct.unpack("<I", b)[0] if b else 0

    def u8(self, a: int) -> int:
        b = self.read(a, 1)
        return b[0] if b else 0

    def f32(self, a: int) -> float | None:
        b = self.read(a, 4)
        return struct.unpack("<f", b)[0] if b else None

    def il2cpp_string(self, ptr: int) -> str | None:
        if not ptr:
            return None
        n = self.u32(ptr + STRING_LENGTH)
        if n == 0 or n > 256:
            return None
        raw = self.read(ptr + STRING_CHARS, n * 2)
        return raw.decode("utf-16-le", "replace") if raw else None

    def class_name(self, obj: int) -> str | None:
        if not obj:
            return None
        klass = self.u64(obj)
        name_ptr = self.u64(klass + CLASS_NAME) if klass else 0
        raw = self.read(name_ptr, 64) if name_ptr else None
        if not raw:
            return None
        return raw.split(b"\0", 1)[0].decode("utf-8", "replace")

    def is_a(self, obj: int, expect: str) -> bool:
        """True if obj is of class expect or inherits from it."""
        klass = self.u64(obj) if obj else 0
        for _ in range(16):
            if not klass:
                return False
            raw = self.read(self.u64(klass + CLASS_NAME), 64)
            if raw and raw.split(b"\0", 1)[0] == expect.encode():
                return True
            klass = self.u64(klass + CLASS_PARENT)
        return False

    def regions(self):
        mbi = MEMORY_BASIC_INFORMATION()
        address = 0
        while kernel32.VirtualQueryEx(self.handle, ctypes.c_void_p(address), ctypes.byref(mbi),
                                      ctypes.sizeof(mbi)):
            yield mbi.BaseAddress, mbi.RegionSize, mbi.State, mbi.Protect, mbi.Type
            nxt = mbi.BaseAddress + mbi.RegionSize
            if nxt <= address:
                break
            address = nxt

    def mapped_file(self, address: int) -> str:
        buf = ctypes.create_unicode_buffer(1024)
        n = kernel32.K32GetMappedFileNameW(self.handle, ctypes.c_void_p(address), buf, 1024)
        return buf.value if n else ""


def readable(state: int, protect: int) -> bool:
    return state == MEM_COMMIT and not (protect & PAGE_GUARD) and protect != PAGE_NOACCESS and protect != 0

# ---------------------------------------------------------------------------
# Metadata (file on disk, read only)


class Metadata:
    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            self.head = f.read(64)
            magic, version = struct.unpack_from("<Ii", self.head, 0)
            if magic != 0xFAB11BAF:
                raise ValueError("global-metadata.dat is encrypted or unknown")
            self.version = version
            self.string_offset, self.string_size = struct.unpack_from("<ii", self.head, 0x18)
            f.seek(self.string_offset)
            self.strings = f.read(self.string_size)

    def name_offsets(self, name: str) -> list[int]:
        """Offsets (from file start) of all exact matches of name in the string table."""
        needle = b"\0" + name.encode() + b"\0"
        out, start = [], 0
        if self.strings.startswith(needle[1:]):
            out.append(self.string_offset)
        while True:
            i = self.strings.find(needle, start)
            if i < 0:
                return out
            out.append(self.string_offset + i + 1)
            start = i + 1


def game_paths(exe: str) -> tuple[str, str]:
    game_dir = os.path.dirname(exe)
    meta = os.path.join(game_dir, "Phasmophobia_Data", "il2cpp_data", "Metadata", "global-metadata.dat")
    steamapps = os.path.dirname(os.path.dirname(game_dir))
    manifest = os.path.join(steamapps, "appmanifest_739630.acf")
    return meta, manifest


def installed_build_guid(exe: str) -> str | None:
    path = os.path.join(os.path.dirname(exe), "Phasmophobia_Data", "boot.config")
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            m = re.search(r"^build-guid=(\w+)", f.read(), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def installed_build_id(manifest: str) -> str | None:
    try:
        with open(manifest, encoding="utf-8", errors="replace") as f:
            m = re.search(r'"buildid"\s+"(\d+)"', f.read())
        return m.group(1) if m else None
    except OSError:
        return None

# ---------------------------------------------------------------------------
# Find classes in the process


class ClassFinder:
    """Finds Il2CppClass structs by their name.

    1. Where is global-metadata.dat mapped in the game's memory?
    2. Address of the class name = base + offset from the file.
    3. Search writable memory for a pointer to that name
       (Il2CppClass.name at +0x10).
    4. A candidate is valid if static_fields[0] is an instance of exactly that class.
    """

    CHUNK = 32 * 1024 * 1024

    def __init__(self, reader: Reader, meta: Metadata):
        self.r = reader
        self.meta = meta
        self.meta_base = 0
        self.candidates: dict[str, list[int]] = {}

    def locate_metadata(self) -> int:
        for base, size, state, protect, mtype in self.r.regions():
            if mtype == MEM_MAPPED and "global-metadata.dat" in self.r.mapped_file(base).lower():
                if self.r.read(base, 64) == self.meta.head:
                    self.meta_base = base
                    return base
        # Fallback: file header at the start of a readable region
        for base, size, state, protect, mtype in self.r.regions():
            if readable(state, protect) and size >= len(self.meta.head):
                if self.r.read(base, 64) == self.meta.head:
                    self.meta_base = base
                    return base
        return 0

    def scan(self, names: list[str]) -> None:
        targets: dict[bytes, str] = {}
        for name in names:
            for off in self.meta.name_offsets(name):
                targets[struct.pack("<Q", self.meta_base + off)] = name
            self.candidates.setdefault(name, [])
        for base, size, state, protect, mtype in self.r.regions():
            if not readable(state, protect) or protect not in WRITABLE_PROTECT:
                continue
            pos = base
            end = base + size
            while pos < end:
                n = min(self.CHUNK, end - pos)
                data = self.r.read(pos, n)
                if data:
                    for pattern, name in targets.items():
                        i = data.find(pattern)
                        while i >= 0:
                            if i % 8 == 0:
                                klass = pos + i - CLASS_NAME
                                if klass not in self.candidates[name]:
                                    self.candidates[name].append(klass)
                            i = data.find(pattern, i + 1)
                pos += n

    def instance(self, name: str) -> int:
        """Current singleton instance of the class, or 0."""
        for klass in self.candidates.get(name, []):
            statics = self.r.u64(klass + CLASS_STATIC_FIELDS)
            inst = self.r.u64(statics) if statics else 0
            if inst and self.r.u64(inst) == klass and self.r.u64(inst + OBJ_CACHED_PTR):
                return inst
        return 0

# ---------------------------------------------------------------------------
# Read the game state


class Poller:
    def __init__(self, reader: Reader, finder: ClassFinder):
        self.r = reader
        self.f = finder
        self.problems: list[str] = []

    def follow(self, obj: int, field: str, expect: str) -> int:
        """Read a pointer field and check that its target has the expected class."""
        if not obj:
            return 0
        target = self.r.u64(obj + OFF[field])
        if not target:
            return 0
        name = self.r.class_name(target)
        if not self.r.is_a(target, expect):
            self.problems.append(f"{field} (+0x{OFF[field]:X}) points to '{name}' instead of {expect}")
            return 0
        return target

    def room_name(self, room: int) -> str | None:
        return self.r.il2cpp_string(self.r.u64(room + OFF["LevelRoom.roomName"])) if room else None

    def poll(self) -> dict:
        self.problems = []
        s: dict = {"phase": "Menu", "players": None, "sanity": None, "player_room": None,
                   "temperature": None, "ghost_type": None, "ghost_secondary_type": None, "ghost_name": None,
                   "favourite_room": None, "ghost_room": None, "hunting": None, "hunting_sdk": None,
                   "hunted_recently": None, "speed": None, "dead": None, "journal": None}
        net = self.f.instance("Network")
        if net:
            s["phase"] = "Lobby"
            player = self.follow(net, "Network.localPlayer", "Player")
            s["players"] = self.player_count(net)
            if player:
                s["dead"] = bool(self.r.u8(player + OFF["Player.isDead"]))
                room = self.follow(player, "Player.currentRoom", "LevelRoom")
                s["player_room"] = self.room_name(room)
                if room:
                    t = self.r.f32(room + OFF["LevelRoom.temperature"])
                    s["temperature"] = round(t, 1) if t is not None and -100 < t < 200 else None
                sanity = self.follow(player, "Player.playerSanity", "PlayerSanity")
                if sanity:
                    ins = self.r.f32(sanity + OFF["PlayerSanity.insanity"])
                    if ins is not None and -1 <= ins <= 200:
                        s["sanity"] = round(max(0.0, min(100.0, 100 - ins)))
        level = self.f.instance("LevelController")
        if not level:
            return s
        s["phase"] = "Contract"
        if net and player:
            s["journal"] = self.journal(player)
        s["ghost_room"] = self.room_name(self.follow(level, "LevelController.currentGhostRoom", "LevelRoom"))
        ghost = self.follow(level, "LevelController.currentGhost", "GhostAI")
        if not ghost:
            return s
        s["hunting"] = bool(self.r.u8(ghost + OFF["GhostAI.isHunting"]))
        s["hunting_sdk"] = bool(self.r.u8(ghost + OFF["GhostAI.isHunting_sdk"]))
        s["hunted_recently"] = bool(self.r.u8(ghost + OFF["GhostAI.hasHuntedRecently"]))
        speed = self.r.f32(ghost + OFF["GhostAI.defaultSpeed"])
        s["speed"] = round(speed, 2) if speed is not None and 0 < speed < 50 else None
        info = self.follow(ghost, "GhostAI.ghostInfo", "GhostInfo")
        if not info:
            return s
        traits = info + OFF["GhostInfo.traits"]
        primary = self.r.u32(traits + TRAITS_PRIMARY)
        secondary = self.r.u32(traits + TRAITS_SECONDARY)
        if primary < len(GHOST_TYPES):
            s["ghost_type"] = GHOST_TYPES[primary]
        else:
            self.problems.append("ghost type number outside the known list")
        if secondary != primary and secondary < len(GHOST_TYPES):
            s["ghost_secondary_type"] = GHOST_TYPES[secondary]
        s["ghost_name"] = self.r.il2cpp_string(self.r.u64(traits + TRAITS_NAME))
        s["favourite_room"] = self.room_name(self.follow(info, "GhostInfo.favouriteRoom", "LevelRoom"))
        return s

    def journal(self, player: int) -> dict | None:
        """The player's own marks in the journal. Contains nothing about the real ghost."""
        jc = self.follow(player, "Player.journal", "JournalController")
        buttons = self.follow(jc, "JournalController.evidenceButtons", "EvidenceButton[]")
        if not buttons:
            return None
        n = self.r.u32(buttons + ARRAY_LENGTH)
        if n != len(EVIDENCE):
            self.problems.append(f"journal has {n} evidence types instead of {len(EVIDENCE)}")
            return None
        out: dict = {"found": [], "ruled_out": [], "open": [], "possible_ghosts": None}
        keys = ("open", "found", "ruled_out")
        for i, name in enumerate(EVIDENCE):
            button = self.r.u64(buttons + ARRAY_DATA + i * 8)
            state = self.r.u32(button + OFF["EvidenceButton.state"]) if button else len(keys)
            if state >= len(keys):
                self.problems.append(f"journal: unexpected state for {name}")
                return None
            out[keys[state]].append(name)
        lst = self.r.u64(jc + OFF["JournalController.possibleGhosts"])
        size = self.r.u32(lst + LIST_SIZE) if lst else None
        out["possible_ghosts"] = size if size is not None and size <= len(GHOST_TYPES) else None
        chosen = self.r.u32(jc + OFF["JournalController.selectedGhost"])
        # 0 is the initial value: "Spirit selected" and "nothing selected" cannot be told apart.
        out["selected"] = GHOST_TYPES[chosen] if 0 < chosen < len(GHOST_TYPES) else None
        return out

    def player_count(self, net: int) -> int | None:
        lst = self.r.u64(net + OFF["Network.playersData"])
        if not lst:
            return None
        items = self.r.u64(lst + LIST_ITEMS)
        size = self.r.u32(lst + LIST_SIZE)
        if not items or size > 64:
            return None
        count = 0
        for i in range(size):
            spot = self.r.u64(items + ARRAY_DATA + i * 8)
            if spot and self.r.u64(spot + OFF["PlayerSpot.player"]):
                count += 1
        return count

    def dump(self, path: str) -> None:
        """Pointer map of the main objects, to find wrong offsets."""
        lines = [f"Dump {dt.datetime.now():%Y-%m-%d %H:%M:%S}"]
        objs = {"Network": self.f.instance("Network"), "LevelController": self.f.instance("LevelController")}
        if objs["Network"]:
            objs["Player"] = self.r.u64(objs["Network"] + OFF["Network.localPlayer"])
        if objs["LevelController"]:
            objs["GhostAI"] = self.r.u64(objs["LevelController"] + OFF["LevelController.currentGhost"])
            if objs["GhostAI"]:
                objs["GhostInfo"] = self.r.u64(objs["GhostAI"] + OFF["GhostAI.ghostInfo"])
        for label, obj in objs.items():
            lines.append(f"\n== {label} @ 0x{obj:X} ({self.r.class_name(obj)})")
            if not obj:
                continue
            for off in range(0x18, 0x200, 8):
                if label == "GhostInfo" and 0x28 <= off < 0x68:
                    # Spoiler protection: the type numbers live here. Show pointers only.
                    v = self.r.u64(obj + off)
                    if v <= 0x10000 or not self.r.class_name(v):
                        lines.append(f"  +0x{off:03X}  (hidden)")
                        continue
                v = self.r.u64(obj + off)
                cn = self.r.class_name(v) if v > 0x10000 else None
                lines.append(f"  +0x{off:03X}  0x{v:016X}  {cn or ''}")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

# ---------------------------------------------------------------------------
# Output


def yn(v) -> str:
    return "?" if v is None else ("yes" if v else "no")


def show(s: dict, show_type: bool, problems: list[str]) -> None:
    now = dt.datetime.now().strftime("%H:%M:%S")
    print(f"\n[{now}] Phase: {s['phase']} | Players: {s['players'] if s['players'] is not None else '?'}"
          f" | Sanity: {str(s['sanity']) + ' %' if s['sanity'] is not None else '?'}"
          f" | Dead: {yn(s['dead'])}")
    if s["phase"] == "Contract":
        if show_type:
            kind = s["ghost_type"] or "?"
            if s["ghost_secondary_type"]:
                kind += f" / {s['ghost_secondary_type']}"
            kind += f" ({s['ghost_name']})" if s["ghost_name"] else ""
        else:
            kind = "(hidden, mode hints)"
        print(f"  Ghost: {kind}")
        print(f"  Favourite room: {s['favourite_room'] or '?'} | currently in: {s['ghost_room'] or '?'}")
        print(f"  Hunt: {yn(s['hunting'])}  (0xF1: {yn(s['hunting_sdk'])})"
              f" | Recent hunt attempt: {yn(s['hunted_recently'])} | Speed: {s['speed'] or '?'}")
    if s["player_room"]:
        temp = f" ({s['temperature']} °C)" if s["temperature"] is not None else ""
        print(f"  You are in: {s['player_room']}{temp}")
    for p in problems:
        print(f"  ! Offset check: {p}")


def log_round(s: dict, last: dict) -> None:
    key = (s["ghost_type"], s["ghost_name"], s["favourite_room"])
    if s["ghost_type"] and key != last.get("key"):
        last["key"] = key
        with open(ROUND_LOG, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}  Type={s['ghost_type']}"
                    f"{'/' + s['ghost_secondary_type'] if s['ghost_secondary_type'] else ''}"
                    f"  Name={s['ghost_name']}  Room={s['favourite_room']}\n")

# ---------------------------------------------------------------------------
# Main program


def self_test(meta_path: str) -> int:
    m = Metadata(meta_path)
    print(f"Metadata version {m.version}, string table {m.string_size} bytes")
    ok = True
    for name in ("Network", "LevelController", "GhostAI", "GhostInfo", "LevelRoom", "Player", "PlayerSanity"):
        offs = m.name_offsets(name)
        print(f"  {name:16} {len(offs)} matches")
        ok &= bool(offs)
    return 0 if ok else 1


def state_line(s: dict) -> tuple:
    """Value to detect whether anything changed (ignores temperature noise)."""
    return (s["phase"], s["players"], s["sanity"], s["dead"], s["player_room"], s["ghost_room"],
            s["favourite_room"], s["hunting"], s["hunted_recently"])


def main() -> int:
    ap = argparse.ArgumentParser(description="Phasmophobia memory reader (read-only)")
    ap.add_argument("--mode", choices=ps.MODES, default="hints",
                    help="hints: ghost type hidden (default); all: include the type")
    ap.add_argument("--all", action="store_true", help="short for --mode all")
    ap.add_argument("--interval", type=float, default=0.5, help="seconds between two readings")
    ap.add_argument("--ignore-version", action="store_true",
                    help="read even if the game version differs (only for re-measuring after updates)")
    ap.add_argument("--self-test", action="store_true", help="only check the metadata file")
    ap.add_argument("--dump", action="store_true", help="write a pointer map to offsets-dump.txt")
    ap.add_argument("--once", action="store_true", help="exit after one reading")
    ap.add_argument("--game", default=r"C:\Program Files (x86)\Steam\steamapps\common\Phasmophobia\Phasmophobia.exe",
                    help="path to Phasmophobia.exe (for --self-test)")
    args = ap.parse_args()
    mode = "all" if args.all else args.mode

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if struct.calcsize("P") != 8:
        print("Please use 64-bit Python.")
        return 2
    if args.self_test:
        return self_test(game_paths(args.game)[0])

    print(f"Mode: {mode}. State file: {ps.STATE_FILE}")
    last_round: dict = {}
    waiting_written = False
    while True:
        pid = find_pid(PROCESS_NAME)
        if not pid:
            if not waiting_written:
                print("Phasmophobia is not running. Waiting ... (Ctrl+C to quit)")
                ps.write_state(ps.build_state(None, mode, phase="Game not running"))
                waiting_written = True
            if args.once:
                return 1
            time.sleep(5)
            continue
        waiting_written = False
        try:
            reader = Reader(pid)
        except OSError as e:
            print(e)
            return 1
        try:
            exe = reader.image_path()
            meta_path, manifest = game_paths(exe)
            version = {"build": installed_build_id(manifest), "build_guid": installed_build_guid(exe),
                       "expected_build": EXPECTED_BUILD_ID, "game_version": EXPECTED_GAME_VERSION}
            if (version["build"], version["build_guid"]) != (EXPECTED_BUILD_ID, EXPECTED_BUILD_GUID):
                msg = (f"Game version does not match: Steam build {version['build']}, GUID {version['build_guid']}. "
                       f"The offsets are for build {EXPECTED_BUILD_ID}. After a game update they have to be "
                       "measured again.")
                if not args.ignore_version:
                    print("STOPPED: " + msg)
                    ps.write_state(ps.build_state(None, mode, phase="Wrong game version",
                                                  problems=[msg], version=version))
                    return 3
                print("WARNING: " + msg)
            meta = Metadata(meta_path)
            finder = ClassFinder(reader, meta)
            print("Looking for metadata in game memory ...")
            if not finder.locate_metadata():
                print("Metadata not found in memory (game still loading?). Trying again in 10 s.")
                if args.once:
                    return 1
                time.sleep(10)
                continue
            poller = Poller(reader, finder)
            detector = ps.EventDetector()
            rounds = ps.RoundResult()
            last_scan = 0.0
            last_line, last_print = None, 0.0
            while reader.alive():
                # Il2CppClass structs keep their address for the lifetime of the process,
                # so candidates found once are enough. Only search again if there are
                # none yet (otherwise the search would block reading in the lobby
                # every 20 s).
                need = [n for n in ("Network", "LevelController") if not finder.candidates.get(n)]
                if need and time.time() - last_scan > 20:
                    t0 = time.time()
                    ps.write_state(ps.build_state(None, mode, phase="Searching classes", version=version))
                    finder.scan(need)
                    last_scan = time.time()
                    print(f"Class search {need}: {time.time() - t0:.1f} s, candidates "
                          + ", ".join(f"{n}={len(finder.candidates[n])}" for n in need))
                s = poller.poll()
                locked = s["players"] is not None and s["players"] > 1
                ps.write_state(ps.build_state(s, mode, locked=locked,
                                              problems=poller.problems, version=version))
                if locked:
                    if last_line != "locked":
                        print("More than 1 player in the lobby. Output locked (solo only).")
                        last_line = "locked"
                else:
                    events = detector.update(s, time.time())
                    result = rounds.update(s, time.time())
                    if result and ps.write_state(result, ps.RESULT_FILE):
                        events.append(ps.event("result", time.time()))
                    ps.append_events(events)
                    for e in events:
                        print(f"  >> {e['text']}")
                    line = state_line(s)
                    if line != last_line or time.time() - last_print > 15 or args.once:
                        show(s, mode == "all", poller.problems)
                        last_line, last_print = line, time.time()
                    log_round(s, last_round)
                    if args.dump:
                        poller.dump(DUMP_FILE)
                        print(f"Pointer map written: {DUMP_FILE}")
                        args.dump = False
                if args.once:
                    return 0
                time.sleep(args.interval)
            print("Game process ended.")
            ps.write_state(ps.build_state(None, mode, phase="Game not running", version=version))
        finally:
            reader.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped.")
