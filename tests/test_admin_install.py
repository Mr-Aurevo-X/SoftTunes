# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""SoftTunes runs as administrator: it is built as one folder and installed in
Program Files, never extracted to %TEMP% (REGLES: apps that run as admin)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AdminInstallTests(unittest.TestCase):
    def test_spec_builds_one_folder(self) -> None:
        spec = (ROOT / "host" / "Opti.spec").read_text(encoding="utf-8")
        self.assertIn("exclude_binaries=True", spec)
        self.assertIn("COLLECT(", spec)
        self.assertNotIn("runtime_tmpdir", spec)
        self.assertIn("uac_admin=True", spec)

    def test_installer_ships_the_folder_to_program_files(self) -> None:
        cfg = json.loads((ROOT / "installer" / "installer.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["layout"], "onedir")
        self.assertEqual(cfg["source"], "dist/SoftTunes")
        self.assertEqual(cfg["privileges"], "admin")
        self.assertEqual(cfg["appId"], "AA0C291A-092E-4A24-B931-AB3A99333B68")
        self.assertEqual(cfg["licenseFile"], "LICENSE")
        iss = (ROOT / "installer" / "app.iss").read_text(encoding="utf-8")
        self.assertIn("DefaultDirName={autopf}\\{#AppName}", iss)
        admin = iss[iss.index('#if Privileges == "admin"'):]
        self.assertIn("DisableDirPage=yes", admin)
        self.assertIn("UsePreviousAppDir=no", admin)

    def test_old_per_user_copy_is_reported_not_run(self) -> None:
        iss = (ROOT / "installer" / "app.iss").read_text(encoding="utf-8")
        self.assertIn("RegQueryStringValue(HKCU, Key, 'Inno Setup: App Path'", iss)
        self.assertIn("OldCopyPerUser", iss)
        code = iss[iss.index("[Code]"):]
        self.assertNotIn("UninstallString", code)

    def test_launch_after_setup_runs_as_the_original_user(self) -> None:
        iss = (ROOT / "installer" / "app.iss").read_text(encoding="utf-8")
        run = [line for line in iss.splitlines() if line.startswith('Filename: "{app}\\{#ExeName}"')]
        self.assertEqual(len(run), 1)
        flags = run[0].split("Flags:")[1].split()
        self.assertIn("runasoriginaluser", flags)
        self.assertIn("postinstall", flags)
        self.assertNotIn("runascurrentuser", flags)

    def test_uninstall_removes_signing_key_and_no_profile_in_app(self) -> None:
        custom = (ROOT / "installer" / "softtunes-custom.iss").read_text(encoding="utf-8")
        self.assertNotIn('{app}\\webview', custom)
        self.assertIn('Subkey: "Software\\SoftTunes"; Flags: dontcreatekey uninsdeletekey', custom)
        self.assertNotIn("{localappdata}\\SoftTunes", custom)


if __name__ == "__main__":
    unittest.main()
