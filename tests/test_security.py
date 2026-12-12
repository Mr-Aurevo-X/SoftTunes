# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""SoftTunes runs as administrator. These tests check that a program without admin
rights cannot steer what it runs, reads or writes (REGLES: apps that run as admin).
No test changes a Windows setting."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))

import about_support  # noqa: E402
import opti_host  # noqa: E402
import release_notice  # noqa: E402
import shell_open  # noqa: E402
import webview_guard  # noqa: E402


class HostTests(unittest.TestCase):
    def test_powershell_comes_from_system32(self) -> None:
        exe = Path(opti_host.powershell_exe())
        self.assertTrue(exe.is_absolute())
        self.assertEqual(exe.parent.parent.parent, shell_open.system_dir())

    def test_backend_env_ignores_user_path_and_modules(self) -> None:
        fake = {"PATH": r"C:\Users\x\evil", "PSModulePath": r"C:\Users\x\mods", "WEBVIEW2_USER_DATA_FOLDER": "x"}
        with mock.patch.dict(os.environ, fake):
            env = opti_host.backend_env(Path(r"C:\data"))
        self.assertNotIn("evil", env["PATH"])
        self.assertNotIn("mods", env["PSModulePath"])
        self.assertNotIn("WEBVIEW2_USER_DATA_FOLDER", env)
        self.assertEqual(env["OPTI_DATA_DIR"], r"C:\data")

    def test_webview2_overrides_dropped(self) -> None:
        env = {name: "x" for name in opti_host.WEBVIEW2_ENV_OVERRIDES}
        env["KEEP"] = "1"
        opti_host.drop_webview2_overrides(env)
        self.assertEqual(env, {"KEEP": "1"})

    def test_response_parsed_from_marked_line_only(self) -> None:
        out = 'noise\n{"ok": false}\n@@OPTI-RESPONSE@@{"ok": true, "data": 1}\n'
        self.assertEqual(opti_host.parse_backend_output(out), {"ok": True, "data": 1})
        self.assertIsNone(opti_host.parse_backend_output('{"ok": true}'))

    def test_no_temp_files_for_requests(self) -> None:
        src = (ROOT / "host" / "opti_host.py").read_text(encoding="utf-8")
        self.assertNotIn("mkstemp", src)
        self.assertNotIn("-InFile", src)

    def test_frozen_ui_is_bundled_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
                sys, "_MEIPASS", tmp, create=True
            ):
                self.assertEqual(opti_host.ui_dir(), Path(tmp) / "ui")

    def test_webview_storage_only_when_frozen_admin(self) -> None:
        with mock.patch.object(opti_host, "is_admin", return_value=True):
            self.assertIsNone(opti_host.webview_storage_dir())

    def test_ui_guard_allows_only_ui_files(self) -> None:
        root = ROOT / "ui"
        self.assertTrue(webview_guard.is_allowed_ui_url((root / "index.html").as_uri(), root))
        self.assertFalse(webview_guard.is_allowed_ui_url("https://example.com/", root))
        self.assertFalse(webview_guard.is_allowed_ui_url((ROOT / "README.md").as_uri(), root))

    def test_links_open_without_admin_token(self) -> None:
        with mock.patch.object(shell_open, "_is_admin", return_value=True), mock.patch.object(
            shell_open.subprocess, "Popen"
        ) as popen:
            shell_open.open_url("https://github.com/Mr-Aurevo-X/SoftTunes")
        args = popen.call_args[0][0]
        self.assertTrue(args[0].lower().endswith("explorer.exe"))

    def test_open_path_removed(self) -> None:
        self.assertFalse(hasattr(opti_host.Api, "open_path"))

    def test_update_check_has_no_token_or_gh(self) -> None:
        src = (ROOT / "host" / "release_notice.py").read_text(encoding="utf-8")
        for needle in ("GITHUB_TOKEN", "GH_TOKEN", '"gh"', "subprocess"):
            self.assertNotIn(needle, src)
        self.assertEqual(
            release_notice.user_agent("v2.1.0"),
            "SoftTunes/2.1.0 (+https://github.com/Mr-Aurevo-X/SoftTunes)",
        )


class SafeUserPathTests(unittest.TestCase):
    def test_outside_profile_refused_when_admin(self) -> None:
        with mock.patch.object(about_support, "_is_admin", return_value=True):
            with self.assertRaises(OSError):
                about_support.assert_safe_user_path(Path(r"C:\Windows\System32\x.json"))

    def test_junction_refused_when_admin(self) -> None:
        profile = about_support.user_profile_dir()
        assert profile is not None
        with tempfile.TemporaryDirectory(dir=profile) as tmp:
            target = Path(tmp) / "target"
            target.mkdir()
            link = Path(tmp) / "link"
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
            try:
                with mock.patch.object(about_support, "_is_admin", return_value=True):
                    with self.assertRaises(OSError):
                        about_support.assert_safe_user_path(link / "settings.json")
                    about_support.assert_safe_user_path(target / "settings.json")
            finally:
                os.rmdir(link)


def run_backend(script: str, data_dir: Path) -> str:
    """Dot-source the backend modules and run a short script, without admin rights."""
    loader = (
        "$Global:OptiRoot = '{root}'; $Global:OptiDataDir = '{data}';"
        "foreach ($m in Get-ChildItem -LiteralPath '{root}\\modules' -Filter *.ps1) {{ . $m.FullName }};"
    ).format(root=ROOT, data=data_dir)
    ps = shell_open.system_dir() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    out = subprocess.run(
        [str(ps), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", loader + script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    return (out.stdout or "") + (out.stderr or "")


class BackendTests(unittest.TestCase):
    """Refusals are checked before any change: nothing here modifies Windows."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_undo_id_cannot_leave_the_folder(self) -> None:
        out = run_backend(
            "$r = Invoke-OptiUndo -Id '..\\..\\x'; Write-Output ('RESULT=' + $r.Success)",
            self.data,
        )
        self.assertIn("RESULT=False", out)

    def test_unsigned_undo_entry_is_not_replayed(self) -> None:
        undo = self.data / "undo"
        undo.mkdir()
        entry_id = "20260101_120000_startup-evil"
        (undo / f"{entry_id}.json").write_text(
            json.dumps({"id": entry_id, "name": "startup-evil", "data": {"hive": "HKCU:\\Software\\x", "name": "a", "command": "b"}}),
            encoding="utf-8",
        )
        out = run_backend(
            f"$r = Invoke-OptiUndo -Id '{entry_id}'; Write-Output ('RESULT=' + $r.Success + ' ' + $r.Message)",
            self.data,
        )
        self.assertIn("RESULT=False", out)
        self.assertIn("not replayed", out)

    def test_service_outside_list_is_skipped(self) -> None:
        out = run_backend(
            "$r = Set-OptiGamingServices -DisableNames @('WinDefend','Win*','Spooler');"
            "Write-Output ('CHANGED=' + $r.changed.Count + ' SKIPPED=' + $r.skipped.Count)",
            self.data,
        )
        self.assertIn("CHANGED=0 SKIPPED=3", out)

    def test_startup_item_must_exist_server_side(self) -> None:
        out = run_backend(
            "$r = Disable-OptiStartupItems -Items @(@{ Name = '*'; Hive = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' },"
            " @{ Name = 'x'; Hive = 'StartupFolder'; Command = 'C:\\Windows\\win.ini' });"
            "Write-Output ('DISABLED=' + $r.disabled.Count + ' SKIPPED=' + $r.skipped.Count)",
            self.data,
        )
        self.assertIn("DISABLED=0 SKIPPED=2", out)

    def test_cleanup_does_not_follow_junctions(self) -> None:
        cache = self.data / "cache"
        keep = self.data / "keep"
        cache.mkdir()
        keep.mkdir()
        (keep / "precious.txt").write_text("x", encoding="utf-8")
        (cache / "junk.bin").write_text("x", encoding="utf-8")
        subprocess.run(["cmd", "/c", "mklink", "/J", str(cache / "link"), str(keep)], check=True, capture_output=True)
        run_backend(f"Remove-OptiTreeNoFollow -Path '{cache}'", self.data)
        self.assertTrue((keep / "precious.txt").is_file())
        self.assertFalse((cache / "junk.bin").exists())
        self.assertFalse((cache / "link").exists())


class ExposedApiTests(unittest.TestCase):
    """pywebview exposes every public method and walks every public object attribute."""

    EXPECTED = {
        "cancel_action", "check_latest_release", "copy_crypto_address", "get_about_local_paths",
        "get_action_progress", "get_action_result", "get_fps_overlay_status", "get_fps_sample",
        "get_overlay_config", "get_suite_accent", "get_suite_language", "get_suite_settings",
        "get_update_check_pref", "get_window_bounds", "list_crypto_donations", "open_release_page",
        "open_support_url", "open_url", "prepare_action", "run", "set_overlay_config",
        "set_suite_language", "set_update_check_pref", "set_window_bounds", "start_action",
        "start_fps_monitor", "start_fps_overlay", "stop_fps_monitor", "stop_fps_overlay",
        "window_close", "window_minimize", "window_start_drag", "window_start_resize",
        "window_toggle_maximize",
    }

    def test_only_the_page_api_is_exposed(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        exposed = {name for name in dir(api) if not name.startswith("_")}
        self.assertEqual(exposed, self.EXPECTED)
        for name in exposed:
            self.assertTrue(callable(getattr(api, name)), name)

    def test_removed_actions_are_refused(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        for action in ("saveProfile", "applyProfile", "removeBloat", "setNetworkTweaks", "setTimer"):
            self.assertIn("inconnue", api.run(action, {})["error"])
            self.assertIn("inconnue", api.prepare_action(action, {})["error"])


if __name__ == "__main__":
    unittest.main()
