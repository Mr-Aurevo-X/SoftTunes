# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""SoftTunes runs as administrator. These tests check that a program without admin
rights cannot steer what it runs, reads or writes (REGLES: apps that run as admin).
No test changes a Windows setting."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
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

    def test_elevated_profile_goes_to_program_data_never_the_app_folder(self) -> None:
        sentinel = Path(r"C:\ProgramData\Mr-Aurevo-X\SoftTunes\WebView2\S-1-5-21-1")
        with mock.patch.object(opti_host, "is_admin", return_value=True), mock.patch.object(
            opti_host.webview_profile, "elevated_profile_dir", return_value=sentinel
        ) as made, mock.patch.object(
            opti_host, "softtunes_data_dir", side_effect=AssertionError("no user folder when elevated")
        ):
            for frozen in (False, True):
                with mock.patch.object(sys, "frozen", frozen, create=True):
                    self.assertEqual(opti_host.webview_storage_dir(), sentinel)
        self.assertEqual(made.call_count, 2)

    def test_not_elevated_profile_is_per_user_never_temp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "Local" / "SoftTunes"
            with mock.patch.object(opti_host, "is_admin", return_value=False), mock.patch.object(
                opti_host, "softtunes_data_dir", return_value=local
            ):
                self.assertEqual(opti_host.webview_storage_dir(), local / "WebView2")
        real = os.path.abspath(str(opti_host.softtunes_data_dir())).lower()
        self.assertTrue(real.startswith(os.path.abspath(os.environ["LOCALAPPDATA"]).lower()))
        self.assertFalse(real.startswith(os.path.abspath(tempfile.gettempdir()).lower()))

    def test_not_elevated_profile_refused_through_a_junction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "SoftTunes"
            target = Path(tmp) / "elsewhere"
            local.mkdir()
            target.mkdir()
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(local / "WebView2"), str(target)], check=True, capture_output=True
            )
            with mock.patch.object(opti_host, "is_admin", return_value=False), mock.patch.object(
                opti_host, "softtunes_data_dir", return_value=local
            ):
                with self.assertRaises(OSError):
                    opti_host.webview_storage_dir()
            os.rmdir(local / "WebView2")

    def test_elevated_profile_is_not_deleted_on_close(self) -> None:
        class FakeEdgeChrome:
            def clear_user_data(self) -> None:
                raise AssertionError("pywebview rmtree as admin")

        module = type(sys)("fake_edgechromium")
        module.EdgeChrome = FakeEdgeChrome
        with mock.patch.object(opti_host, "is_admin", return_value=True):
            self.assertTrue(opti_host.keep_profile_on_close(module))
        FakeEdgeChrome().clear_user_data()  # no longer deletes anything
        with mock.patch.object(opti_host, "is_admin", return_value=False):
            self.assertFalse(opti_host.keep_profile_on_close(module))

    def test_pywebview_cleanup_is_the_one_we_turn_off(self) -> None:
        import webview

        source = (Path(webview.__file__).parent / "platforms" / "edgechromium.py").read_text(encoding="utf-8")
        self.assertIn("def clear_user_data(self):", source)
        self.assertIn("shutil.rmtree(self.user_data_folder)", source)

    def test_ui_guard_allows_only_ui_files(self) -> None:
        root = ROOT / "ui"
        self.assertTrue(webview_guard.is_allowed_ui_url((root / "index.html").as_uri(), root))
        self.assertFalse(webview_guard.is_allowed_ui_url("https://example.com/", root))
        self.assertFalse(webview_guard.is_allowed_ui_url((ROOT / "README.md").as_uri(), root))

    def test_links_open_without_admin_token(self) -> None:
        with mock.patch.object(shell_open, "_is_admin", return_value=True), mock.patch.object(
            shell_open.subprocess, "Popen"
        ) as popen:
            shell_open.open_url("https://github.com/MrAurevo/SoftTunes")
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
            "SoftTunes/2.1.0 (+https://github.com/MrAurevo/SoftTunes)",
        )


class SafeUserPathTests(unittest.TestCase):
    def test_outside_profile_refused_when_admin(self) -> None:
        with mock.patch.object(about_support, "_is_admin", return_value=True):
            with self.assertRaises(OSError):
                about_support.assert_safe_user_path(Path(r"C:\Windows\System32\x.json"))

    def test_junction_refused_when_admin(self) -> None:
        # A stand-in profile in a temporary folder: nothing is created in the real profile.
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            target.mkdir()
            link = Path(tmp) / "link"
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
            try:
                with mock.patch.object(about_support, "_is_admin", return_value=True), mock.patch.object(
                    about_support, "user_profile_dir", return_value=Path(tmp)
                ):
                    with self.assertRaises(OSError):
                        about_support.assert_safe_user_path(link / "settings.json")
                    about_support.assert_safe_user_path(target / "settings.json")
            finally:
                os.rmdir(link)


# Every command that could change the real Windows (services, registry, power plan,
# restore point, processes, folders outside the test folder) is replaced, after the
# modules are loaded, by a stub that only records the call. The tests then check that
# no call was recorded: a broken guard shows up as a failure, never as a real change.
# Run-key access, the admin check and the undo signing key (HKLM) are stubbed too, and
# the startup list is a fake one: nothing real is read or written.
SANDBOX = r"""
$Global:SandboxCalls = New-Object System.Collections.ArrayList
function Global:Add-SandboxCall([string]$What) { [void]$Global:SandboxCalls.Add($What) }
foreach ($name in @('Stop-Service', 'Set-Service', 'Start-Service', 'Restart-Service', 'Set-ItemProperty',
                    'New-ItemProperty', 'Remove-ItemProperty', 'Rename-ItemProperty', 'Move-Item',
                    'Copy-Item', 'Checkpoint-Computer', 'Start-Process', 'Enable-ComputerRestore',
                    'Disable-ComputerRestore', 'Set-NetAdapterAdvancedProperty', 'Set-MpPreference', 'Set-DnsClientServerAddress',
                    'powercfg', 'powercfg.exe', 'reg', 'reg.exe', 'sc', 'sc.exe', 'bcdedit', 'bcdedit.exe',
                    'netsh', 'netsh.exe', 'nvidia-smi', 'nvidia-smi.exe', 'schtasks', 'schtasks.exe')) {
    Set-Item -Path ("function:global:" + $name) -Value ([scriptblock]::Create("Add-SandboxCall '$name'"))
}
function Global:New-Item {
    param([string]$ItemType, [string]$Path, [string]$Name, [object]$Value, [switch]$Force,
          [Parameter(ValueFromRemainingArguments = $true)]$Rest)
    $full = $null
    try { $full = [IO.Path]::GetFullPath($Path) } catch { }
    if (-not $full -or -not $full.StartsWith($Global:OptiDataDir, [StringComparison]::OrdinalIgnoreCase)) {
        Add-SandboxCall ("New-Item " + $Path); return
    }
    Microsoft.PowerShell.Management\New-Item -ItemType $ItemType -Path $Path -Force:$Force
}
function Global:Remove-Item {
    param([string]$Path, [string]$LiteralPath, [switch]$Recurse, [switch]$Force,
          [Parameter(ValueFromRemainingArguments = $true)]$Rest)
    $p = if ($LiteralPath) { $LiteralPath } else { $Path }
    $full = $null
    try { $full = [IO.Path]::GetFullPath($p) } catch { }
    if (-not $full -or -not $full.StartsWith($Global:OptiDataDir, [StringComparison]::OrdinalIgnoreCase)) {
        Add-SandboxCall ("Remove-Item " + $p); return
    }
    Microsoft.PowerShell.Management\Remove-Item -LiteralPath $full -Recurse:$Recurse -Force:$Force
}
# The modules write the registry through .NET: reads go to an absent test key, writes are refused.
$Global:RealOpenOptiRegKey = ${function:Open-OptiRegKey}
function Global:Get-OptiRegLocation {
    param([string]$Path)
    return @{ Root = [Microsoft.Win32.Registry]::CurrentUser; Sub = ('Software\_EssaiSoftTunes\absent\' + ($Path -replace ':', '')) }
}
function Global:Open-OptiRegKey { Add-SandboxCall 'Open-OptiRegKey'; throw 'sandbox: no registry write' }
function Global:Test-OptiAdmin { return $false }
function Global:Get-OptiUndoKey { return $null }
function Global:Get-OptiRunKeyHandle { Add-SandboxCall 'Get-OptiRunKeyHandle'; throw 'sandbox: no real Run key' }
function Global:Get-OptiStartupItems {
    return @([pscustomobject]@{ Name = 'SandboxEntry'; Hive = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run';
                                Command = 'sandbox.exe'; Protected = $false })
}
"""

SANDBOX_REPORT = "; Write-Output ('SANDBOX_CALLS=' + $Global:SandboxCalls.Count + ' ' + ($Global:SandboxCalls -join ','))"


def _is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return True  # unknown: refuse


def run_backend(script: str, data_dir: Path) -> str:
    """Dot-source the backend modules and run a short script in the sandbox, never as admin."""
    if _is_admin():
        raise unittest.SkipTest("backend tests never run as administrator")
    data = Path(data_dir).resolve()
    tmp_root = Path(tempfile.gettempdir()).resolve()
    if tmp_root not in data.parents:
        raise unittest.SkipTest(f"test data folder is not a temporary folder: {data}")
    loader = (
        "$Global:OptiRoot = '{root}'; $Global:OptiDataDir = '{data}';"
        # Read as UTF-8, like api/Invoke-OptiApi.ps1 (PowerShell 5.1 reads a file without BOM as ANSI).
        "$u8 = New-Object System.Text.UTF8Encoding $false;"
        "foreach ($m in Get-ChildItem -LiteralPath '{root}\\modules' -Filter *.ps1) "
        "{{ . ([scriptblock]::Create([IO.File]::ReadAllText($m.FullName, $u8))) }};"
    ).format(root=ROOT, data=data)
    script = loader + SANDBOX + script + SANDBOX_REPORT
    ps = shell_open.system_dir() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    out = subprocess.run(
        [str(ps), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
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
        self.assertIn("SANDBOX_CALLS=0 ", out)
        self.assertIn("not replayed", out)

    def test_service_outside_list_is_skipped(self) -> None:
        out = run_backend(
            "$r = Set-OptiGamingServices -DisableNames @('WinDefend','Win*','Spooler');"
            "Write-Output ('CHANGED=' + $r.changed.Count + ' SKIPPED=' + $r.skipped.Count)",
            self.data,
        )
        self.assertIn("CHANGED=0 SKIPPED=3", out)
        self.assertIn("SANDBOX_CALLS=0 ", out)

    def test_startup_item_must_exist_server_side(self) -> None:
        out = run_backend(
            "$r = Disable-OptiStartupItems -Items @(@{ Name = '*'; Hive = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' },"
            " @{ Name = 'x'; Hive = 'StartupFolder'; Command = 'C:\\Windows\\win.ini' });"
            "Write-Output ('DISABLED=' + $r.disabled.Count + ' SKIPPED=' + $r.skipped.Count)",
            self.data,
        )
        self.assertIn("DISABLED=0 SKIPPED=2", out)
        self.assertIn("SANDBOX_CALLS=0 ", out)

    def test_cleanup_does_not_follow_junctions(self) -> None:
        cache = self.data / "cache"
        keep = self.data / "keep"
        cache.mkdir()
        keep.mkdir()
        (keep / "precious.txt").write_text("x", encoding="utf-8")
        (cache / "junk.bin").write_text("x", encoding="utf-8")
        subprocess.run(["cmd", "/c", "mklink", "/J", str(cache / "link"), str(keep)], check=True, capture_output=True)
        out = run_backend(f"Remove-OptiTreeNoFollow -Path '{cache}'", self.data)
        self.assertIn("SANDBOX_CALLS=0 ", out)
        self.assertTrue((keep / "precious.txt").is_file())
        self.assertFalse((cache / "junk.bin").exists())
        self.assertFalse((cache / "link").exists())


    def test_sandbox_catches_every_system_change(self) -> None:
        out = run_backend(
            # Each probe is harmless even if the sandbox failed: names that do not exist,
            # read-only arguments, no -Force, a missing program.
            "Stop-Service -Name 'SoftTunesSandboxProbe'; Set-Service -Name 'SoftTunesSandboxProbe' -StartupType Manual;"
            " powercfg /list; Set-ItemProperty -Path 'HKCU:\\Software\\SoftTunesSandboxProbe\\none' -Name a -Value 1;"
            " New-Item -Path 'HKCU:\\Software\\SoftTunesSandboxProbe\\none\\none';"
            " Remove-Item -LiteralPath (Join-Path $env:TEMP 'softtunes-sandbox-probe-missing');"
            " try { Remove-OptiRunValue -Hive 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run'"
            " -Name 'SoftTunesSandboxProbeMissing' } catch { };"
            " Checkpoint-Computer -Description 'SoftTunesSandboxProbe'; Start-Process 'softtunes-sandbox-probe-missing.exe';"
            " Write-Output ('ADMIN=' + (Test-OptiAdmin) + ' KEY=' + ($null -eq (Get-OptiUndoKey)))",
            self.data,
        )
        self.assertIn("ADMIN=False KEY=True", out)
        self.assertIn("SANDBOX_CALLS=9 ", out)

    def test_startup_list_is_a_fake_one(self) -> None:
        out = run_backend(
            "$r = Disable-OptiStartupItems -Items @(@{ Name = 'SandboxEntry';"
            " Hive = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' });"
            "Write-Output ('DISABLED=' + $r.disabled.Count)",
            self.data,
        )
        # The fake entry is accepted, then its removal is stopped by the sandbox.
        self.assertIn("DISABLED=0", out)
        self.assertIn("SANDBOX_CALLS=1 Get-OptiRunKeyHandle", out)


class ExposedApiTests(unittest.TestCase):
    """pywebview exposes every public method and walks every public object attribute."""

    def test_only_the_page_api_is_exposed(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        exposed = {name for name in dir(api) if not name.startswith("_")}
        self.assertEqual(exposed, set(webview_guard.PAGE_API))
        for name in exposed:
            self.assertTrue(callable(getattr(api, name)), name)

    def test_removed_actions_are_refused(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        for action in ("saveProfile", "applyProfile", "removeBloat", "setNetworkTweaks", "setTimer"):
            self.assertIn("inconnue", api.run(action, {})["error"])
            self.assertIn("inconnue", api.prepare_action(action, {})["error"])

    def test_page_cannot_skip_the_confirmation_gate(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        with self.assertRaises(TypeError):
            api.run("setServices", {}, None, True)  # type: ignore[call-arg]
        res = api.run("setServices", {})
        self.assertFalse(res["ok"])
        self.assertTrue(res.get("need_confirm"))


class CancelledJobTests(unittest.TestCase):
    """A cancelled job's worker keeps running for a while: it must not touch the next job."""

    def test_old_worker_does_not_end_the_next_job(self) -> None:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        release = {"old": threading.Event(), "new": threading.Event()}

        def backend(action: str, payload: dict) -> dict:
            release[action].wait(10)
            return {"ok": False, "error": "arrêté", "data": None} if action == "old" else {"ok": True, "data": {}}

        with mock.patch.object(api, "_run_backend", side_effect=backend), mock.patch.object(
            api, "_require_gate", return_value=None
        ), mock.patch.object(opti_host, "action_needs_admin", return_value=False), mock.patch.object(
            api, "_kill_current_proc"
        ):
            self.assertTrue(api.start_action("old")["ok"])
            old = api._job_thread
            api.cancel_action()
            self.assertTrue(api.start_action("new")["ok"])
            new = api._job_thread
            release["old"].set()
            old.join(10)
            self.assertFalse(old.is_alive())
            self.assertTrue(api.get_action_progress()["data"]["running"])
            self.assertFalse(api.start_action("other")["ok"])
            self.assertFalse(api.get_action_result()["ok"])
            self.assertNotIn("arrêté", str(api.get_action_progress()))
            release["new"].set()
            new.join(10)
            self.assertFalse(api.get_action_progress()["data"]["running"])
            self.assertTrue(api.get_action_result()["ok"])


class _FakeWindow:
    """What pywebview's js_bridge_call reads from a window, with evaluate_js recorded."""

    def __init__(self, js_api: object) -> None:
        self._js_api = js_api
        self._functions: dict = {}
        self._callbacks: dict = {}
        self.evaluated: list[str] = []
        self.done = threading.Event()
        self.moved: list = []

    def evaluate_js(self, script: str) -> None:
        self.evaluated.append(script)
        self.done.set()

    def move(self, *args: object) -> None:
        self.moved.append(args)


class BridgeGuardTests(unittest.TestCase):
    """pywebview resolves "a.b" with getattr and filters neither "_" nor "__"."""

    REFUSED = (
        "_api_ps1.write_text", "_ps1_path.write_text", "__class__", "__init__",
        "run.__globals__", "unknown_method", "pywebviewMoveWindow", "pywebviewEventHandler", "", None,
    )

    @classmethod
    def setUpClass(cls) -> None:
        import webview.util as util

        current = util.js_bridge_call
        cls.original = staticmethod(getattr(current, "__wrapped__", current))
        cls.patched = webview_guard.install_bridge_guard()
        cls.util = util

    def _api_with_probe(self) -> tuple[object, Path]:
        api = opti_host.Api(ROOT, Path(tempfile.mkdtemp()))
        probe = Path(tempfile.mkdtemp()) / "probe.ps1"
        probe.write_text("keep", encoding="utf-8")
        api._api_ps1 = probe  # never the real backend script
        return api, probe

    def test_without_the_guard_the_page_reaches_private_attributes(self) -> None:
        api, probe = self._api_with_probe()
        window = _FakeWindow(api)
        self.original(window, "_api_ps1.write_text", ["owned"], "1")
        self.assertTrue(window.done.wait(5))
        self.assertEqual(probe.read_text(encoding="utf-8"), "owned")

    def test_guard_is_installed_in_pywebview(self) -> None:
        self.assertIn("webview.util", self.patched)
        self.assertTrue(webview_guard.bridge_guard_active())
        self.assertTrue(getattr(self.util.js_bridge_call, "_softtunes_bridge_guard", False))

    def test_backend_imported_later_gets_the_guarded_bridge(self) -> None:
        source = (Path(self.util.__file__).parent / "platforms" / "edgechromium.py").read_text(encoding="utf-8")
        self.assertRegex(source, r"from webview\.util import[^\n]*\(?[\s\S]*?js_bridge_call")
        self.assertNotIn("webview.util.js_bridge_call", source)

    def test_refused_names_never_run(self) -> None:
        for name in self.REFUSED:
            with self.subTest(name=name):
                self.assertFalse(webview_guard.is_allowed_bridge_call(name))
                api, probe = self._api_with_probe()
                window = _FakeWindow(api)
                self.util.js_bridge_call(window, name, ["owned"], "1")
                self.assertFalse(window.done.wait(0.3))
                self.assertEqual(window.evaluated, [])
                self.assertEqual(window.moved, [])
                self.assertEqual(probe.read_text(encoding="utf-8"), "keep")

    def test_whitelisted_methods_stay_callable(self) -> None:
        api, _ = self._api_with_probe()
        for name in sorted(webview_guard.PAGE_API):
            with self.subTest(name=name):
                self.assertTrue(webview_guard.is_allowed_bridge_call(name))
                self.assertTrue(callable(getattr(api, name)))
        window = _FakeWindow(api)
        self.util.js_bridge_call(window, "get_suite_language", [], "7")
        self.assertTrue(window.done.wait(5))
        self.assertIn('"get_suite_language"', window.evaluated[0])
        self.assertIn("language", window.evaluated[0])

    def test_pywebview_internal_calls_needed_by_the_app(self) -> None:
        for name in ("pywebviewAsyncCallback", "pywebviewStateUpdate", "pywebviewStateDelete"):
            self.assertTrue(webview_guard.is_allowed_bridge_call(name))


class SharedSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "Mr-Aurevo-X" / "user-settings.json"
        self.path.parent.mkdir()
        patcher = mock.patch.object(about_support, "user_settings_path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_unreadable_file_is_left_untouched(self) -> None:
        for broken in (b'{"accent": "#e03545",', b'["not", "an", "object"]'):
            self.path.write_bytes(broken)
            self.assertFalse(about_support.set_suite_language("en")["ok"])
            self.assertFalse(about_support.set_github_update_check(False)["ok"])
            self.assertEqual(self.path.read_bytes(), broken)

    def test_empty_file_is_filled_again(self) -> None:
        for empty in (b"", b"\xef\xbb\xbf\r\n"):
            self.path.write_bytes(empty)
            self.assertTrue(about_support.set_suite_language("en")["ok"])
            self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {"language": "en"})

    def test_merge_keeps_unknown_keys_and_leaves_no_temp_file(self) -> None:
        self.path.write_text('{"accent": "#e03545"}', encoding="utf-8")
        self.assertTrue(about_support.set_suite_language("en")["ok"])
        self.assertEqual(
            json.loads(self.path.read_text(encoding="utf-8")),
            {"accent": "#e03545", "language": "en"},
        )
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["user-settings.json"])


if __name__ == "__main__":
    unittest.main()
