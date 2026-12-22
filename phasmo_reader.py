"""Phasmophobia-Lesetool.

SPDX-License-Identifier: GPL-3.0-or-later
Ausgangspunkt der Spiel-Offsets: PhasmoSDK und PhasmoHook-Rewind von 0xcds4r (GPL-3.0),
fuer Build 27442193 nachgemessen und korrigiert.

Liest Spielwerte von AUSSEN und NUR LESEND aus dem laufenden Prozess:
OpenProcess mit Leserechten + ReadProcessMemory. Keine Injektion, keine Hooks,
keine Eingaben, kein Schreiben. Startet das Spiel nicht selbst.

Aufruf:
    python phasmo_reader.py              Modus "hinweise" (Geistertyp versteckt)
    python phasmo_reader.py --alles      zeigt auch den Geistertyp (Konsole + Statusdatei)
    python phasmo_reader.py --selbsttest prueft nur die Metadaten-Datei auf der Platte
    python phasmo_reader.py --dump       schreibt eine Zeigerkarte nach offsets-dump.txt

Den echten Typ jeder Runde schreibt das Tool immer in spike-runden.log, damit
man nach der Runde vergleichen kann, ohne waehrenddessen gespoilert zu werden.

Jede Lesung landet in phasmo-state.json (atomar ueberschrieben),
Ereignisse (Jagd, Sanity, Tod, Runde) in phasmo-events.jsonl. Logik dazu in
phasmo_state.py. Bei falscher Spielversion beendet sich das Tool.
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
# Feste Werte

PROCESS_NAME = "Phasmophobia.exe"
EXPECTED_BUILD_ID = "27442193"        # Steam-Build, fuer den die Offsets gedacht sind
EXPECTED_GAME_VERSION = "0.21.1.0"
EXPECTED_BUILD_GUID = "a70fd24f5a0f4fc5894ed186f114d627"   # boot.config

# Nur Leserechte. PROCESS_QUERY_INFORMATION braucht VirtualQueryEx und
# K32GetMappedFileNameW. Ein Test (test_readonly.py) prueft genau diesen Wert.
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
ACCESS = PROCESS_VM_READ | PROCESS_QUERY_INFORMATION

# Il2Cpp-Layout (Unity 6000.0.71f1, 64 Bit)
CLASS_NAME = 0x10            # Il2CppClass.name (char*)
CLASS_PARENT = 0x58          # Il2CppClass.parent (im Spiel geprueft: PCPlayer -> Player)
CLASS_STATIC_FIELDS = 0xB8   # Il2CppClass.static_fields
OBJ_CACHED_PTR = 0x10        # UnityEngine.Object.m_CachedPtr (0 = zerstoert)
STRING_LENGTH = 0x10
STRING_CHARS = 0x14
LIST_ITEMS = 0x10
LIST_SIZE = 0x18
ARRAY_DATA = 0x20

# Spiel-Offsets laut PhasmoSDK (05.12.2026), am 15.12.2026 gegen Build 27241650
# und am 21.12.2026 gegen Build 27442193 (0.21.1.0) geprueft: unveraendert
# im laufenden Spiel geprueft ("geprueft") bzw. korrigiert ("korr.").
# Zeigerfelder prueft das Tool zur Laufzeit ueber den Klassennamen des Ziels.
OFF = {
    "Network.localPlayer": 0x28,          # -> Player
    "Network.playersData": 0x38,          # -> List<PlayerSpot>
    "PlayerSpot.player": 0x38,            # -> Player
    "Player.isDead": 0x28,                # geprueft 15.12. und 21.12. (0.21.1.0). +0x29/+0x2A springen
                                          # ~5 s frueher auf 1, wenn der Geist einen packt (noch ungenutzt)
    "Player.currentRoom": 0x58,           # -> LevelRoom (korr., SDK: 0x48)
    "Player.playerSanity": 0x98,          # -> PlayerSanity (korr., SDK: 0x88)
    "PlayerSanity.insanity": 0x30,        # geprueft
    "Player.journal": 0xD0,               # -> JournalController (geprueft 22.12.)
    "JournalController.evidenceButtons": 0x1A0,  # -> EvidenceButton[7] (geprueft 22.12., alle 7 durchgeklickt)
    "JournalController.possibleGhosts": 0x1C8,   # -> List: nach den Haekchen des Spielers noch moegliche Geister (geprueft)
    "EvidenceButton.state": 0x40,         # 0 leer, 1 angekreuzt, 2 durchgestrichen (geprueft)
    "LevelRoom.roomName": 0x88,           # korr., SDK: 0x80
    "LevelRoom.temperature": 0x90,        # korr. (Rewind: 0x88), noch zu bestaetigen
    "LevelController.currentGhostRoom": 0x38,  # -> LevelRoom (Typ geprueft)
    "LevelController.currentGhost": 0x40,      # -> GhostAI (geprueft)
    "GhostAI.ghostInfo": 0x38,            # -> GhostInfo (geprueft)
    "GhostAI.defaultSpeed": 0xC8,         # geprueft (1.7)
    "GhostAI.hasHuntedRecently": 0xD8,    # geprueft: ja nach Jagdversuch, auch wenn Kruzifix ihn verhindert (~25-50 s)
    "GhostAI.isHunting": 0xF3,            # geprueft in Jagd 15.12. (wie Rewind; SDK-Wert 0xF1 blieb 0)
    "GhostAI.isHunting_sdk": 0xF1,        # zum Vergleich, bewegte sich nicht
    "GhostInfo.traits": 0x28,             # eingebettete Struktur
    "GhostInfo.favouriteRoom": 0x70,      # -> LevelRoom (Typ geprueft)
}
ARRAY_LENGTH = 0x18
# Reihenfolge der Knoepfe im Journal (22.12.2026 an den Beschriftungen abgelesen).
EVIDENCE = ["EMF", "DOTS", "UV", "Kalt", "Orb", "Buch", "SB"]
TRAITS_PRIMARY = 0x00
TRAITS_SECONDARY = 0x04
TRAITS_NAME = 0x20

# Reihenfolge der Spiel-Enum. Schreibweise wie im Spickzettel.
GHOST_TYPES = [
    "Spirit", "Wraith", "Phantom", "Poltergeist", "Banshee", "Jinn", "Mare", "Revenant",
    "Shade", "Dämon", "Yurei", "Oni", "Yokai", "Hantu", "Goryo", "Myling", "Onryo",
    "Zwillinge", "Raiju", "Obake", "Mimic", "Moroi", "Deogen", "Thaye", "None",
    "Gallu", "Dayan", "Obambo", "Kormos", "Aswang", "Deildegast",
]

HERE = os.path.dirname(os.path.abspath(__file__))
ROUND_LOG = os.path.join(HERE, "spike-runden.log")
DUMP_FILE = os.path.join(HERE, "offsets-dump.txt")

# ---------------------------------------------------------------------------
# Windows-API (nur lesende Funktionen)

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
    """Lesezugriff auf einen fremden Prozess. Es gibt hier keine Schreibfunktion."""

    def __init__(self, pid: int):
        self.handle = kernel32.OpenProcess(ACCESS, False, pid)
        if not self.handle:
            raise OSError(f"OpenProcess fehlgeschlagen (Fehler {ctypes.get_last_error()})")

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
        """True, wenn obj die Klasse expect hat oder davon erbt."""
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
# Metadaten (Datei auf der Platte, nur lesen)


class Metadata:
    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            self.head = f.read(64)
            magic, version = struct.unpack_from("<Ii", self.head, 0)
            if magic != 0xFAB11BAF:
                raise ValueError("global-metadata.dat ist verschluesselt oder unbekannt")
            self.version = version
            self.string_offset, self.string_size = struct.unpack_from("<ii", self.head, 0x18)
            f.seek(self.string_offset)
            self.strings = f.read(self.string_size)

    def name_offsets(self, name: str) -> list[int]:
        """Offsets (ab Dateianfang) aller exakten Vorkommen von name in der String-Tabelle."""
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
# Klassen im Prozess finden


class ClassFinder:
    """Findet Il2CppClass-Strukturen ueber ihren Namen.

    1. Wo liegt global-metadata.dat im Spielspeicher?
    2. Die Adresse des Klassennamens = Basis + Offset aus der Datei.
    3. Beschreibbaren Speicher nach einem Zeiger auf diesen Namen durchsuchen
       (Il2CppClass.name bei +0x10).
    4. Gueltig ist ein Kandidat, wenn static_fields[0] eine Instanz genau dieser Klasse ist.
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
        # Fallback: Kopf der Datei am Anfang einer lesbaren Region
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
        """Aktuelle Singleton-Instanz der Klasse oder 0."""
        for klass in self.candidates.get(name, []):
            statics = self.r.u64(klass + CLASS_STATIC_FIELDS)
            inst = self.r.u64(statics) if statics else 0
            if inst and self.r.u64(inst) == klass and self.r.u64(inst + OBJ_CACHED_PTR):
                return inst
        return 0

# ---------------------------------------------------------------------------
# Spielzustand lesen


class Poller:
    def __init__(self, reader: Reader, finder: ClassFinder):
        self.r = reader
        self.f = finder
        self.problems: list[str] = []

    def follow(self, obj: int, field: str, expect: str) -> int:
        """Zeigerfeld lesen und pruefen, ob das Ziel die erwartete Klasse hat."""
        if not obj:
            return 0
        target = self.r.u64(obj + OFF[field])
        if not target:
            return 0
        name = self.r.class_name(target)
        if not self.r.is_a(target, expect):
            self.problems.append(f"{field} (+0x{OFF[field]:X}) zeigt auf '{name}' statt {expect}")
            return 0
        return target

    def room_name(self, room: int) -> str | None:
        return self.r.il2cpp_string(self.r.u64(room + OFF["LevelRoom.roomName"])) if room else None

    def poll(self) -> dict:
        self.problems = []
        s: dict = {"phase": "Menü", "spieler": None, "sanity": None, "spielerraum": None,
                   "temperatur": None, "geist": None, "geist_zweittyp": None, "geist_name": None,
                   "lieblingsraum": None, "geisterraum": None, "jagt": None, "jagt_sdk": None,
                   "kuerzlich_gejagt": None, "tempo": None, "tot": None, "journal": None}
        net = self.f.instance("Network")
        if net:
            s["phase"] = "Lobby"
            player = self.follow(net, "Network.localPlayer", "Player")
            s["spieler"] = self.player_count(net)
            if player:
                s["tot"] = bool(self.r.u8(player + OFF["Player.isDead"]))
                room = self.follow(player, "Player.currentRoom", "LevelRoom")
                s["spielerraum"] = self.room_name(room)
                if room:
                    t = self.r.f32(room + OFF["LevelRoom.temperature"])
                    s["temperatur"] = round(t, 1) if t is not None and -100 < t < 200 else None
                sanity = self.follow(player, "Player.playerSanity", "PlayerSanity")
                if sanity:
                    ins = self.r.f32(sanity + OFF["PlayerSanity.insanity"])
                    if ins is not None and -1 <= ins <= 200:
                        s["sanity"] = round(max(0.0, min(100.0, 100 - ins)))
        level = self.f.instance("LevelController")
        if not level:
            return s
        s["phase"] = "Auftrag"
        if net and player:
            s["journal"] = self.journal(player)
        s["geisterraum"] = self.room_name(self.follow(level, "LevelController.currentGhostRoom", "LevelRoom"))
        ghost = self.follow(level, "LevelController.currentGhost", "GhostAI")
        if not ghost:
            return s
        s["jagt"] = bool(self.r.u8(ghost + OFF["GhostAI.isHunting"]))
        s["jagt_sdk"] = bool(self.r.u8(ghost + OFF["GhostAI.isHunting_sdk"]))
        s["kuerzlich_gejagt"] = bool(self.r.u8(ghost + OFF["GhostAI.hasHuntedRecently"]))
        speed = self.r.f32(ghost + OFF["GhostAI.defaultSpeed"])
        s["tempo"] = round(speed, 2) if speed is not None and 0 < speed < 50 else None
        info = self.follow(ghost, "GhostAI.ghostInfo", "GhostInfo")
        if not info:
            return s
        traits = info + OFF["GhostInfo.traits"]
        primary = self.r.u32(traits + TRAITS_PRIMARY)
        secondary = self.r.u32(traits + TRAITS_SECONDARY)
        if primary < len(GHOST_TYPES):
            s["geist"] = GHOST_TYPES[primary]
        else:
            self.problems.append(f"Geistertyp-Nummer {primary} ausserhalb der Liste")
        if secondary != primary and secondary < len(GHOST_TYPES):
            s["geist_zweittyp"] = GHOST_TYPES[secondary]
        s["geist_name"] = self.r.il2cpp_string(self.r.u64(traits + TRAITS_NAME))
        s["lieblingsraum"] = self.room_name(self.follow(info, "GhostInfo.favouriteRoom", "LevelRoom"))
        return s

    def journal(self, player: int) -> dict | None:
        """Eigene Haekchen des Spielers im Journal. Enthaelt nichts ueber den echten Geist."""
        jc = self.follow(player, "Player.journal", "JournalController")
        buttons = self.follow(jc, "JournalController.evidenceButtons", "EvidenceButton[]")
        if not buttons:
            return None
        n = self.r.u32(buttons + ARRAY_LENGTH)
        if n != len(EVIDENCE):
            self.problems.append(f"Journal hat {n} Beweise statt {len(EVIDENCE)}")
            return None
        out: dict = {"gefunden": [], "ausgeschlossen": [], "offen": [], "moegliche_geister": None}
        keys = ("offen", "gefunden", "ausgeschlossen")
        for i, name in enumerate(EVIDENCE):
            button = self.r.u64(buttons + ARRAY_DATA + i * 8)
            state = self.r.u32(button + OFF["EvidenceButton.state"]) if button else len(keys)
            if state >= len(keys):
                self.problems.append(f"Journal: unerwarteter Zustand bei {name}")
                return None
            out[keys[state]].append(name)
        lst = self.r.u64(jc + OFF["JournalController.possibleGhosts"])
        size = self.r.u32(lst + LIST_SIZE) if lst else None
        out["moegliche_geister"] = size if size is not None and size <= len(GHOST_TYPES) else None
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
        """Zeigerkarte der wichtigsten Objekte, um falsche Offsets zu finden."""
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
                    # Spoilerschutz: dort stehen die Typnummern. Nur Zeiger zeigen.
                    v = self.r.u64(obj + off)
                    if v <= 0x10000 or not self.r.class_name(v):
                        lines.append(f"  +0x{off:03X}  (ausgeblendet)")
                        continue
                v = self.r.u64(obj + off)
                cn = self.r.class_name(v) if v > 0x10000 else None
                lines.append(f"  +0x{off:03X}  0x{v:016X}  {cn or ''}")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

# ---------------------------------------------------------------------------
# Ausgabe


def yn(v) -> str:
    return "?" if v is None else ("ja" if v else "nein")


def show(s: dict, alles: bool, problems: list[str]) -> None:
    now = dt.datetime.now().strftime("%H:%M:%S")
    print(f"\n[{now}] Phase: {s['phase']} | Spieler: {s['spieler'] if s['spieler'] is not None else '?'}"
          f" | Sanity: {str(s['sanity']) + ' %' if s['sanity'] is not None else '?'}"
          f" | tot: {yn(s['tot'])}")
    if s["phase"] == "Auftrag":
        if alles:
            typ = s["geist"] or "?"
            if s["geist_zweittyp"]:
                typ += f" / {s['geist_zweittyp']}"
            typ += f" ({s['geist_name']})" if s["geist_name"] else ""
        else:
            typ = "(versteckt, Modus hinweise)"
        print(f"  Geist: {typ}")
        print(f"  Lieblingsraum: {s['lieblingsraum'] or '?'} | gerade in: {s['geisterraum'] or '?'}")
        print(f"  Jagd: {yn(s['jagt'])}  (0xF1: {yn(s['jagt_sdk'])})"
              f" | Jagdversuch kürzlich: {yn(s['kuerzlich_gejagt'])} | Tempo: {s['tempo'] or '?'}")
    if s["spielerraum"]:
        temp = f" ({s['temperatur']} °C)" if s["temperatur"] is not None else ""
        print(f"  Du bist in: {s['spielerraum']}{temp}")
    for p in problems:
        print(f"  ! Offset-Prüfung: {p}")


def log_round(s: dict, last: dict) -> None:
    key = (s["geist"], s["geist_name"], s["lieblingsraum"])
    if s["geist"] and key != last.get("key"):
        last["key"] = key
        with open(ROUND_LOG, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}  Typ={s['geist']}"
                    f"{'/' + s['geist_zweittyp'] if s['geist_zweittyp'] else ''}"
                    f"  Name={s['geist_name']}  Lieblingsraum={s['lieblingsraum']}\n")

# ---------------------------------------------------------------------------
# Hauptprogramm


def selbsttest(meta_path: str) -> int:
    m = Metadata(meta_path)
    print(f"Metadaten-Version {m.version}, String-Tabelle {m.string_size} Bytes")
    ok = True
    for name in ("Network", "LevelController", "GhostAI", "GhostInfo", "LevelRoom", "Player", "PlayerSanity"):
        offs = m.name_offsets(name)
        print(f"  {name:16} {len(offs)} Vorkommen")
        ok &= bool(offs)
    return 0 if ok else 1


def state_line(s: dict) -> tuple:
    """Vergleichswert fuer 'hat sich etwas geaendert' (ohne Temperatur-Rauschen)."""
    return (s["phase"], s["spieler"], s["sanity"], s["tot"], s["spielerraum"], s["geisterraum"],
            s["lieblingsraum"], s["jagt"], s["kuerzlich_gejagt"])


def main() -> int:
    ap = argparse.ArgumentParser(description="Phasmophobia-Lesetool (nur lesen)")
    ap.add_argument("--modus", choices=ps.MODES, default="hinweise",
                    help="hinweise: Geistertyp versteckt (Standard); alles: mit Typ")
    ap.add_argument("--alles", action="store_true", help="Kurzform fuer --modus alles")
    ap.add_argument("--intervall", type=float, default=0.5, help="Sekunden zwischen zwei Lesungen")
    ap.add_argument("--ohne-versionssperre", action="store_true",
                    help="auch bei anderer Spielversion lesen (nur zum Nachmessen nach Updates)")
    ap.add_argument("--selbsttest", action="store_true", help="nur Metadaten-Datei pruefen")
    ap.add_argument("--dump", action="store_true", help="Zeigerkarte nach offsets-dump.txt schreiben")
    ap.add_argument("--einmal", action="store_true", help="nach einem Durchlauf beenden")
    ap.add_argument("--spiel", default=r"C:\Program Files (x86)\Steam\steamapps\common\Phasmophobia\Phasmophobia.exe",
                    help="Pfad zur Phasmophobia.exe (fuer --selbsttest)")
    args = ap.parse_args()
    modus = "alles" if args.alles else args.modus

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if struct.calcsize("P") != 8:
        print("Bitte 64-Bit-Python verwenden.")
        return 2
    if args.selbsttest:
        return selbsttest(game_paths(args.spiel)[0])

    print(f"Modus: {modus}. Statusdatei: {ps.STATE_FILE}")
    last_round: dict = {}
    waiting_written = False
    while True:
        pid = find_pid(PROCESS_NAME)
        if not pid:
            if not waiting_written:
                print("Phasmophobia läuft nicht. Warte ... (Strg+C beendet)")
                ps.write_state(ps.build_state(None, modus, phase="Spiel aus"))
                waiting_written = True
            if args.einmal:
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
                       "erwartet_build": EXPECTED_BUILD_ID, "spielversion": EXPECTED_GAME_VERSION}
            if (version["build"], version["build_guid"]) != (EXPECTED_BUILD_ID, EXPECTED_BUILD_GUID):
                msg = (f"Spielversion passt nicht: Steam-Build {version['build']}, GUID {version['build_guid']}. "
                       f"Offsets gelten für Build {EXPECTED_BUILD_ID}. Nach einem Spielupdate müssen sie "
                       "neu gemessen werden.")
                if not args.ohne_versionssperre:
                    print("ABBRUCH: " + msg)
                    ps.write_state(ps.build_state(None, modus, phase="falsche Spielversion",
                                                  problems=[msg], version=version))
                    return 3
                print("WARNUNG: " + msg)
            meta = Metadata(meta_path)
            finder = ClassFinder(reader, meta)
            print("Suche Metadaten im Spielspeicher ...")
            if not finder.locate_metadata():
                print("Metadaten nicht im Speicher gefunden (Spiel lädt noch?). Neuer Versuch in 10 s.")
                if args.einmal:
                    return 1
                time.sleep(10)
                continue
            poller = Poller(reader, finder)
            detector = ps.EventDetector()
            last_scan = 0.0
            last_line, last_print = None, 0.0
            while reader.alive():
                # Il2CppClass-Strukturen bleiben fuer die ganze Prozesslaufzeit an
                # derselben Adresse: einmal gefundene Kandidaten reichen. Nur neu
                # suchen, wenn es noch gar keine gibt (sonst blockiert die Suche
                # in der Lobby alle 20 s das Lesen).
                need = [n for n in ("Network", "LevelController") if not finder.candidates.get(n)]
                if need and time.time() - last_scan > 20:
                    t0 = time.time()
                    ps.write_state(ps.build_state(None, modus, phase="Klassensuche", version=version))
                    finder.scan(need)
                    last_scan = time.time()
                    print(f"Klassensuche {need}: {time.time() - t0:.1f} s, Kandidaten "
                          + ", ".join(f"{n}={len(finder.candidates[n])}" for n in need))
                s = poller.poll()
                gesperrt = s["spieler"] is not None and s["spieler"] > 1
                ps.write_state(ps.build_state(s, modus, gesperrt=gesperrt,
                                              problems=poller.problems, version=version))
                if gesperrt:
                    if last_line != "gesperrt":
                        print("Mehr als 1 Spieler in der Lobby. Ausgabe gesperrt (nur Solo).")
                        last_line = "gesperrt"
                else:
                    events = detector.update(s, time.time())
                    ps.append_events(events)
                    for e in events:
                        print(f"  >> {e['text']}")
                    line = state_line(s)
                    if line != last_line or time.time() - last_print > 15 or args.einmal:
                        show(s, modus == "alles", poller.problems)
                        last_line, last_print = line, time.time()
                    log_round(s, last_round)
                    if args.dump:
                        poller.dump(DUMP_FILE)
                        print(f"Zeigerkarte geschrieben: {DUMP_FILE}")
                        args.dump = False
                if args.einmal:
                    return 0
                time.sleep(args.intervall)
            print("Spielprozess beendet.")
            ps.write_state(ps.build_state(None, modus, phase="Spiel aus", version=version))
        finally:
            reader.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nBeendet.")
