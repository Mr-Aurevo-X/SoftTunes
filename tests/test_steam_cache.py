# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""Steam shader cache: found in every Steam library, and nothing else can be cleaned.
Everything happens in a temporary folder: the real Steam folder is never read or cleaned."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_security import run_backend


def quoted(path: object) -> str:
    return "'" + str(path).replace("'", "''") + "'"


class SteamShaderCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name).resolve()
        self.steam = self.data / "Program Files (x86)" / "Steam"
        self.library = self.data / "Bibliothèque"
        for base in (self.steam, self.library):
            (base / "steamapps" / "shadercache" / "570").mkdir(parents=True)
            (base / "steamapps" / "shadercache" / "570" / "a.bin").write_bytes(b"x" * 1000)
            (base / "steamapps" / "common").mkdir()
            (base / "steamapps" / "common" / "game.exe").write_bytes(b"x")
        self.vdf(self.steam, self.library)

    def vdf(self, *libraries: object) -> None:
        body = "".join(
            '\t"%d"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"apps"\n\t\t{\n\t\t\t"570"\t\t"123"\n\t\t}\n\t}\n'
            % (i, str(lib).replace("\\", "\\\\"))
            for i, lib in enumerate(libraries)
        )
        (self.steam / "steamapps" / "libraryfolders.vdf").write_text('"libraryfolders"\n{\n' + body + "}\n", encoding="utf-8")

    def run_ps(self, script: str, root: object = None) -> str:
        root = str(self.steam).replace("\\", "/").lower() if root is None else root
        fake = (
            f"function Global:Get-OptiSteamRoot {{ return {quoted(root)} }};"
            # Only the Steam entry: a broken filter must never reach a real cache.
            "$real = ${function:Get-OptiCleanupTargets};"
            "function Global:Get-OptiCleanupTargets { @(& $real | Where-Object { $_.id -eq 'steam_shader' }) };"
            "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false;"
        )
        out = run_backend(fake + script, self.data)
        self.assertIn("SANDBOX_CALLS=0 ", out)
        return out

    def test_every_library_is_found_once(self) -> None:
        out = self.run_ps("Get-OptiSteamShaderPaths | ForEach-Object { 'P=' + $_ }")
        found = [line[2:].strip().lower() for line in out.splitlines() if line.startswith("P=")]
        want = [str(b / "steamapps" / "shadercache").lower() for b in (self.steam, self.library)]
        self.assertEqual(found, want)

    def test_old_library_file_and_missing_library_file(self) -> None:
        vdf = self.steam / "steamapps" / "libraryfolders.vdf"
        escaped = str(self.library).replace("\\", "\\\\")
        vdf.write_text(f'"LibraryFolders"\n{{\n\t"ContentStatsID"\t"-42"\n\t"1"\t\t"{escaped}"\n}}\n', encoding="utf-8")
        self.assertIn("N=2", self.run_ps("'N=' + @(Get-OptiSteamShaderPaths).Count"))
        vdf.unlink()
        self.assertIn("N=1", self.run_ps("'N=' + @(Get-OptiSteamShaderPaths).Count"))

    def test_scan_then_clean_only_the_shader_caches(self) -> None:
        out = self.run_ps(
            "$s = Invoke-OptiCleanupScan; 'SCAN=' + $s.items.Count + ' ' + $s.items[0].exists + ' ' + $s.totalBytes;"
            "$r = Invoke-OptiCleanupRun -Ids @('steam_shader'); 'FREED=' + $r.freedBytes + ' ERR=' + $r.errors.Count"
        )
        self.assertIn("SCAN=1 True 2000", out)
        self.assertIn("FREED=2000 ERR=0", out)
        for base in (self.steam, self.library):
            self.assertEqual(list((base / "steamapps" / "shadercache").iterdir()), [])
            self.assertTrue((base / "steamapps" / "common" / "game.exe").is_file())

    def test_nothing_selected_cleans_nothing(self) -> None:
        for ids in ("-Ids @()", "-Ids @($null)", "", "-Ids @('unknown')"):
            with self.subTest(ids=ids):
                out = self.run_ps(
                    f"$r = Invoke-OptiCleanupRun {ids}; 'FREED=' + $r.freedBytes + ' N=' + @($r.cleaned).Count"
                )
                self.assertIn("FREED=0 N=0", out)
                for base in (self.steam, self.library):
                    self.assertTrue((base / "steamapps" / "shadercache" / "570" / "a.bin").is_file())

    def test_page_stops_before_asking_when_nothing_is_ticked(self) -> None:
        app = (Path(__file__).resolve().parents[1] / "ui" / "app.js").read_text(encoding="utf-8")
        handler = app.split('$("#btnRunClean")', 1)[1].split("runJob(", 1)[0]
        self.assertIn("if (!ids.length)", handler)
        self.assertLess(handler.index("if (!ids.length)"), handler.index("askConfirm("))

    def test_no_steam_or_bad_steam_path(self) -> None:
        for root in ("", "  ", "C:\\", "C:", "\\\\server\\share", "relative\\Steam"):
            with self.subTest(root=root):
                out = self.run_ps(
                    "$s = Invoke-OptiCleanupScan; 'SCAN=' + @($s.items).Count + ' ' + $s.totalBytes;"
                    "$r = Invoke-OptiCleanupRun -Ids @('steam_shader'); 'FREED=' + $r.freedBytes",
                    root,
                )
                self.assertIn("SCAN=0 0", out)
                self.assertIn("FREED=0", out)

    def test_only_a_shader_cache_folder_is_accepted(self) -> None:
        bad = ["", " ", "C:\\", "C:\\Windows", "C:\\steamapps\\shadercache", "C:\\Steam\\steamapps",
               "C:\\Steam\\steamapps\\common", "C:\\Steam\\steamapps\\shadercache\\..\\common",
               "C:\\Steam\\steamapps\\shadercache2", "\\\\srv\\Steam\\steamapps\\shadercache",
               "\\\\?\\C:\\Steam\\steamapps\\shadercache", "Steam\\steamapps\\shadercache"]
        tests = ";".join(
            f"try {{ Assert-OptiSteamShaderPath -Path {quoted(p)}; 'ACCEPTED {i}' }} catch {{ 'REFUSED' }}"
            for i, p in enumerate(bad)
        )
        out = self.run_ps(tests + f"; Assert-OptiSteamShaderPath -Path {quoted(self.steam / 'steamapps' / 'shadercache')}; 'GOOD'")
        self.assertNotIn("ACCEPTED", out)
        self.assertEqual(out.count("REFUSED"), len(bad))
        self.assertIn("GOOD", out)

    def test_library_behind_a_junction_is_refused(self) -> None:
        link = self.data / "lien"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(self.library)], check=True, capture_output=True)
        self.addCleanup(os.rmdir, link)
        self.vdf(link)
        out = self.run_ps(
            "$r = Invoke-OptiCleanupRun -Ids @('steam_shader'); 'FREED=' + $r.freedBytes;"
            f"$t = @{{ id = 'steam_shader'; name = 'x'; paths = @({quoted(link / 'steamapps' / 'shadercache')}) }};"
            "function Global:Get-OptiCleanupTargets { @($t) };"
            "$r = Invoke-OptiCleanupRun -Ids @('steam_shader'); 'FREED2=' + $r.freedBytes + ' ERR=' + $r.errors.Count"
        )
        self.assertIn("FREED=1000", out)  # the Steam folder itself only
        self.assertIn("FREED2=0 ERR=1", out)
        self.assertTrue((self.library / "steamapps" / "shadercache" / "570" / "a.bin").is_file())


if __name__ == "__main__":
    unittest.main()
