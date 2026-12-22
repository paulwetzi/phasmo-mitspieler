"""Stellt sicher, dass phasmo_reader.py nichts im Spiel veraendern kann.

Start: python -m unittest test_readonly -v
"""

import ast
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE_FILE = os.path.join(HERE, "phasmo_reader.py")

# Alles, womit man in einen fremden Prozess schreiben, Code einschleusen,
# ihn debuggen oder Eingaben simulieren koennte.
FORBIDDEN = [
    "WriteProcessMemory", "NtWriteVirtualMemory", "VirtualProtectEx", "VirtualAllocEx",
    "CreateRemoteThread", "NtCreateThreadEx", "QueueUserAPC", "SetThreadContext",
    "DebugActiveProcess", "LoadLibrary", "SetWindowsHookEx",
    "SendInput", "keybd_event", "mouse_event", "PostMessage", "SendMessage",
    "PROCESS_VM_WRITE", "PROCESS_VM_OPERATION", "PROCESS_ALL_ACCESS",
    "PROCESS_CREATE_THREAD", "TerminateProcess", "subprocess", "os.system",
]


class ReadOnlyTest(unittest.TestCase):
    def setUp(self):
        with open(SOURCE_FILE, encoding="utf-8") as f:
            self.source = f.read()

    def test_no_forbidden_api(self):
        for word in FORBIDDEN:
            self.assertNotIn(word, self.source, f"verbotene API im Code: {word}")

    def test_access_mask_is_read_only(self):
        import phasmo_reader as pr
        # PROCESS_VM_READ (0x10) | PROCESS_QUERY_INFORMATION (0x400), sonst nichts
        self.assertEqual(pr.ACCESS, 0x0410)

    def test_only_listed_kernel32_functions(self):
        allowed = {
            "OpenProcess", "CloseHandle", "ReadProcessMemory", "VirtualQueryEx",
            "K32GetMappedFileNameW", "QueryFullProcessImageNameW", "GetExitCodeProcess",
            "CreateToolhelp32Snapshot", "Process32FirstW", "Process32NextW",
        }
        used = set()
        for node in ast.walk(ast.parse(self.source)):
            if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                    and node.value.id == "kernel32"):
                used.add(node.attr)
        self.assertTrue(used <= allowed, f"nicht freigegebene kernel32-Funktionen: {used - allowed}")

    def test_helpers_have_no_process_access(self):
        # Statuslogik und MCP-Server duerfen das Spiel gar nicht anfassen.
        for name in ("phasmo_state.py", "phasmo_mcp.py"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                src = f.read()
            for word in ("ctypes", "kernel32", "OpenProcess", "ReadProcessMemory", "Phasmophobia.exe"):
                self.assertNotIn(word, src, f"{name} enthaelt {word}")

    def test_no_file_writes_into_game_folder(self):
        # Das Tool schreibt nur in den eigenen Projektordner (HERE).
        self.assertNotIn("steamapps\\common\\Phasmophobia\\", self.source.replace(
            'r"C:\\Program Files (x86)\\Steam\\steamapps\\common\\Phasmophobia\\Phasmophobia.exe"', ""))


if __name__ == "__main__":
    unittest.main()
