# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""The "(Test)" variant installed next to the public SoftTunes (host/test_build.py).

Each case runs in its own Python, seen as not elevated, with throwaway user folders:
the names are chosen once, when the modules load. No test changes a Windows setting.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("LOCALAPPDATA", "APPDATA", "TEMP", "TMP", "USERPROFILE", "ProgramData")

PROBE = r"""
import json, sys
from pathlib import Path
root, exe, frozen = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "1"
sys.path.insert(0, str(root / "host"))
if frozen:
    sys.frozen, sys.executable = True, str(exe)
import about_support, opti_host, test_build, webview_profile
about_support._is_admin = lambda: False
opti_host.is_admin = lambda: True
opti_host.resource_dir = lambda: root

parts = []
webview_profile._protected_dir = lambda path, *a: parts.append(path)
webview_profile.elevated_profile_dir(base=Path("X:/"), user_sid="S-1-5-21-1")
language = (opti_host.resolve_suite_language("fr"), opti_host.resolve_suite_accent())
updates = about_support.is_github_update_check_enabled()
about_support.set_suite_language("fr")

class Stop(Exception): pass
titles = []
def window(**kwargs):
    titles.append(kwargs["title"])
    raise Stop
opti_host.create_tool_window = window
sys.argv = ["SoftTunes"]
try:
    opti_host.main()
except Stop:
    pass
print(json.dumps({
    "test": test_build.is_test_build(), "data": about_support.softtunes_data_dir().name,
    "profile": parts[1].name, "title": titles[0], "read": language, "after": opti_host.resolve_suite_language("fr"),
    "updates": updates, "settings": opti_host.Api.get_suite_settings(None),
}))
"""


class TestBuildVariant(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="softtunes-variant-")).resolve()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.exe = self.dir / "SoftTunes.exe"
        self.exe.write_bytes(b"")
        for name in FOLDERS:
            (self.dir / name).mkdir()
        self.shared = self.dir / "LOCALAPPDATA" / "Mr-Aurevo-X" / "user-settings.json"
        self.shared.parent.mkdir()
        self.shared.write_text('{"language": "en", "accent": "#123456"}', encoding="utf-8")

    def probe(self, *, frozen: bool, marker: bool) -> dict:
        if marker:
            (self.dir / "test-build.json").write_text('{"app":"SoftTunes","version":"9"}', encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MRAUREVOX_", "OPTI_"))}
        env.update({name: str(self.dir / name) for name in FOLDERS})
        r = subprocess.run([sys.executable, "-c", PROBE, str(ROOT), str(self.exe), "1" if frozen else "0"],
                           capture_output=True, text=True, check=False, cwd=self.dir, env=env,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def assert_public(self, got: dict) -> None:
        self.assertFalse(got["test"] or got["settings"]["test"])
        self.assertEqual((got["data"], got["profile"]), ("SoftTunes", "SoftTunes"))
        self.assertRegex(got["title"], r"^SoftTunes \d+\.\d+\.\d+$")
        self.assertEqual((got["read"], got["after"]), (["en", "#123456"], "fr"))
        self.assertEqual(json.loads(self.shared.read_text(encoding="utf-8"))["language"], "fr")
        self.assertTrue(got["updates"])

    def test_public_app_is_unchanged(self) -> None:
        self.assert_public(self.probe(frozen=True, marker=False))

    def test_marker_only_counts_next_to_the_packaged_exe(self) -> None:
        self.assert_public(self.probe(frozen=False, marker=True))

    def test_variant_keeps_apart(self) -> None:
        before = self.shared.read_bytes()
        got = self.probe(frozen=True, marker=True)
        self.assertTrue(got["test"] and got["settings"]["test"])
        self.assertEqual((got["data"], got["profile"]), ("SoftTunes (Test)", "SoftTunes (Test)"))
        self.assertRegex(got["title"], r"^SoftTunes \d+\.\d+\.\d+ \(Test\)$")
        self.assertEqual(got["read"], ["en", "#123456"], "shared language and accent are still read")
        self.assertEqual(got["after"], "fr", "its own choice wins")
        self.assertEqual(self.shared.read_bytes(), before, "the shared settings are never changed")
        self.assertFalse(got["updates"], "no update offered to a test version")

    def undo_key(self, marker: bool) -> str:
        """The registry path Undo.ps1 picks (only computed, never opened)."""
        inner = self.dir / "_internal" / "modules"
        shutil.copytree(ROOT / "modules", inner)
        if marker:
            (self.dir / "test-build.json").write_text("{}", encoding="utf-8")
        ps = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        r = subprocess.run(
            [str(ps), "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
             f". '{inner / 'Core.ps1'}'; . '{inner / 'Undo.ps1'}'; Get-OptiUndoKeyPath"],
            capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_undo_key_of_the_public_app(self) -> None:
        self.assertEqual(self.undo_key(marker=False), r"SOFTWARE\SoftTunes\Security")

    def test_undo_key_of_the_variant(self) -> None:
        self.assertEqual(self.undo_key(marker=True), r"SOFTWARE\SoftTunes (Test)\Security")

    def test_uninstalling_the_variant_never_touches_the_public_key(self) -> None:
        iss = (ROOT / "installer" / "softtunes-custom.iss").read_text(encoding="utf-8-sig")
        test, public = iss.split("#ifdef TestBuild", 1)[1].split("#endif", 1)[0].split("#else")
        self.assertIn(r'Subkey: "Software\{#AppName}"; Flags: dontcreatekey uninsdeletekey', test)
        self.assertIn(r'Name: "{localappdata}\{#AppName}"', test)
        self.assertNotIn(r"Software\SoftTunes", test)
        self.assertEqual(public.strip().splitlines(), [
            "[Registry]", r'Root: HKLM64; Subkey: "Software\SoftTunes"; Flags: dontcreatekey uninsdeletekey'])

    def test_ids_differ_and_public_id_is_the_permanent_one(self) -> None:
        cfg = json.loads((ROOT / "installer" / "installer.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(cfg["appId"], "AA0C291A-092E-4A24-B931-AB3A99333B68")
        self.assertEqual(cfg["testAppId"], "8AAF5F49-ACE7-4EC4-9EE1-9191AE1F68EF")


if __name__ == "__main__":
    unittest.main()
