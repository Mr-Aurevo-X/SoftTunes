# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply then Undo gives back the exact same state, and no registry key is ever emptied.

Nothing real is changed: the registry paths of the modules are redirected under
HKCU\\Software\\_EssaiSoftTunes (deleted afterwards), and services, adapters, powercfg and
the undo signing key are fakes."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
import uuid
import winreg
from pathlib import Path

from test_security import ROOT, run_backend

HKCU = winreg.HKEY_CURRENT_USER
SANDBOX_ROOT = "Software\\_EssaiSoftTunes"

GAMEBAR = "HKCU\\Software\\Microsoft\\GameBar"
GAMEDVR = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\GameDVR"
CONFIGSTORE = "HKCU\\System\\GameConfigStore"
QUIET = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\QuietHours"
VISUALFX = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\VisualEffects"
DESKTOP = "HKCU\\Control Panel\\Desktop"
METRICS = "HKCU\\Control Panel\\Desktop\\WindowMetrics"
PERSONALIZE = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize"
RUN = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"
GRAPHICS = "HKLM\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers"
SERVICES = "HKLM\\SYSTEM\\CurrentControlSet\\Services"
MMCS = "HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Multimedia\\SystemProfile"

DWORD, SZ, EXPAND, BINARY = winreg.REG_DWORD, winreg.REG_SZ, winreg.REG_EXPAND_SZ, winreg.REG_BINARY

# Fakes loaded after the modules (and after the sandbox of test_security.py).
FAKES = r"""
$Global:Fake = '__ROOT__'
function Global:Get-OptiRegLocation {
    param([string]$Path)
    if ($Path -notmatch '^(HKCU|HKLM):\\(.+)$') { throw "sandbox: refused $Path" }
    return @{ Root = [Microsoft.Win32.Registry]::CurrentUser; Sub = ($Global:Fake + '\' + $Matches[1] + '\' + $Matches[2]) }
}
function Global:Get-OptiUndoKey { return [byte[]](1..32) }
Set-Item -Path function:global:Open-OptiRegKey -Value $Global:RealOpenOptiRegKey

$Global:WorldPath = Join-Path $Global:OptiDataDir 'world.json'
$Global:World = Get-Content -LiteralPath $Global:WorldPath -Raw -Encoding UTF8 | ConvertFrom-Json
function Global:Save-World { [IO.File]::WriteAllText($Global:WorldPath, ($Global:World | ConvertTo-Json -Depth 8)) }

function Global:Get-NetAdapter { @($Global:World.adapters) }
function Global:Set-DnsClientServerAddress {
    [CmdletBinding()] param([int]$InterfaceIndex, [string[]]$ServerAddresses, [switch]$ResetServerAddresses)
    if ($Global:World.dnsBroken) { throw 'sandbox: DNS refused' }
    $nic = @($Global:World.adapters) | Where-Object { $_.ifIndex -eq $InterfaceIndex }
    foreach ($stack in 'Tcpip', 'Tcpip6') {
        $loc = Get-OptiRegLocation -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$stack\Parameters\Interfaces\$($nic.InterfaceGuid)"
        $mine = @($ServerAddresses | Where-Object { $_ -and (($_ -match ':') -eq ($stack -eq 'Tcpip6')) })
        if (-not $ResetServerAddresses -and $mine.Count -eq 0) { continue }
        $key = $loc.Root.CreateSubKey($loc.Sub)
        $key.SetValue('NameServer', ($mine -join ','), 'String'); $key.Close()
    }
}

function Global:Get-Service {
    [CmdletBinding()] param([string]$Name)
    $s = $Global:World.services.$Name
    if (-not $s) { throw "sandbox: no service $Name" }
    [pscustomobject]@{ Name = $Name; DisplayName = $Name; Status = $s.Status; StartType = $s.StartType
        DependentServices = @($s.Dependents | Where-Object { $_ } | ForEach-Object {
            [pscustomobject]@{ Name = $_; Status = $Global:World.services.$_.Status } }) }
}
function Global:Set-Service {
    [CmdletBinding()] param([string]$Name, [string]$StartupType)
    if (-not $Global:World.servicesBroken) { $Global:World.services.$Name.StartType = $StartupType; Save-World }
}
function Global:Start-Service {
    [CmdletBinding()] param([string]$Name)
    if (-not $Global:World.servicesBroken) { $Global:World.services.$Name.Status = 'Running'; Save-World }
}
function Global:Stop-Service {
    [CmdletBinding()] param([string]$Name, [switch]$Force)
    foreach ($d in @($Global:World.services.$Name.Dependents | Where-Object { $_ })) { $Global:World.services.$d.Status = 'Stopped' }
    $Global:World.services.$Name.Status = 'Stopped'; Save-World
}

function Global:powercfg {
    $a = @($args | ForEach-Object { "$_" })
    $p = $Global:World.power
    $scheme = if ($a.Count -gt 1 -and $a[1] -ne 'SCHEME_CURRENT') { $a[1] } else { $p.active }
    switch ($a[0]) {
        '/getactivescheme' { "Power Scheme GUID: $($p.active)  (Fake)" }
        '/list' { $p.schemes.PSObject.Properties.Name | ForEach-Object { "Power Scheme GUID: $_  (Fake $_)" } }
        '/setactive' { if ($a[1] -ne 'SCHEME_CURRENT') { $p.active = $a[1]; Save-World } }
        '/setacvalueindex' { $p.schemes.$scheme.($a[3]) = [int]$a[4]; Save-World }
        '/query' { }   # hidden settings (boost mode) only show with /qh, like Windows
        '/qh' {
            '    Minimum Possible Setting: 0x00000000'
            '    Current AC Power Setting Index: 0x{0:x8}' -f [int]$p.schemes.$scheme.($a[3])
            '    Current DC Power Setting Index: 0x00000005'
        }
    }
}
function Global:Get-OptiNvidiaSmiPath { return $null }
function Global:Get-OptiNvidiaPowerInfo { return @{ available = $false } }
"""

UNDO_ALL = (
    "; $out = @(); foreach ($i in @(Get-OptiUndoList)) { $r = Invoke-OptiUndo -Id ([string]$i.id);"
    " $out += @{ name = $i.name; ok = [bool]$r.Success; partial = [bool]$r.Partial; message = [string]$r.Message;"
    " summary = [string]$i.summary } }; Write-Output ('UNDO=' + (ConvertTo-Json @($out) -Compress))"
)

BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
PROC_MIN = "893dee8e-2bef-41e0-89c6-b55d0929964c"
PROC_MAX = "bc5038f7-23e0-4960-96da-33abaf5935ec"
BOOST = "be337238-0d82-4146-a960-4f3749d470c7"
ASPM = "ee12f906-d277-404b-b6da-e5fa1a576df5"

ETHERNET = "{11111111-1111-1111-1111-111111111111}"
WIFI = "{22222222-2222-2222-2222-222222222222}"
VIRTUAL = "{33333333-3333-3333-3333-333333333333}"


def fresh_world() -> dict:
    settings = {PROC_MIN: 5, PROC_MAX: 99, BOOST: 1, ASPM: 2}
    return {
        "adapters": [
            {"Name": "Ethernet", "ifIndex": 4, "InterfaceGuid": ETHERNET, "Status": "Up", "InterfaceDescription": "Realtek"},
            {"Name": "Wi-Fi", "ifIndex": 7, "InterfaceGuid": WIFI, "Status": "Up", "InterfaceDescription": "Intel"},
            {"Name": "vEthernet", "ifIndex": 9, "InterfaceGuid": VIRTUAL, "Status": "Up",
             "InterfaceDescription": "Hyper-V Virtual Ethernet Adapter"},
        ],
        "dnsBroken": False,
        "services": {
            "SysMain": {"Status": "Running", "StartType": "Automatic", "Dependents": ["Child"]},
            "Child": {"Status": "Running", "StartType": "Manual", "Dependents": []},
            "DiagTrack": {"Status": "Stopped", "StartType": "Disabled", "Dependents": []},
        },
        "servicesBroken": False,
        "power": {"active": BALANCED, "schemes": {BALANCED: dict(settings), HIGH: dict(settings)}},
    }


def delete_tree(sub: str) -> None:
    try:
        with winreg.OpenKey(HKCU, sub) as key:
            children = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
    except FileNotFoundError:
        return
    for child in children:
        delete_tree(f"{sub}\\{child}")
    winreg.DeleteKey(HKCU, sub)


def dump(sub: str) -> dict | None:
    """Every value (with its type) and subkey under a key; None when the key is absent."""
    try:
        key = winreg.OpenKey(HKCU, sub)
    except FileNotFoundError:
        return None
    with key:
        subkeys, values, _ = winreg.QueryInfoKey(key)
        found = {"values": {}, "keys": {}}
        for i in range(values):
            name, value, kind = winreg.EnumValue(key, i)
            found["values"][name] = (value, kind)
        for i in range(subkeys):
            name = winreg.EnumKey(key, i)
            found["keys"][name] = dump(f"{sub}\\{name}")
    return found


class Sandboxed(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name)
        self.root = f"{SANDBOX_ROOT}\\{uuid.uuid4().hex}"
        winreg.CreateKey(HKCU, f"{self.root}\\HKCU").Close()
        winreg.CreateKey(HKCU, f"{self.root}\\HKLM").Close()
        self.save_world(fresh_world())

    def tearDown(self) -> None:
        delete_tree(self.root)
        try:
            winreg.DeleteKey(HKCU, SANDBOX_ROOT)  # only when no other test uses it
        except OSError:
            pass
        self._tmp.cleanup()

    # --- fake registry -------------------------------------------------
    def put(self, path: str, **values: tuple) -> None:
        with winreg.CreateKey(HKCU, f"{self.root}\\{path}") as key:
            for name, (value, kind) in values.items():
                winreg.SetValueEx(key, name.replace("_sp_", " "), 0, kind, value)

    def busy(self, path: str) -> None:
        """What a real key also holds: other values and a subkey, that must survive."""
        self.put(path, Untouched=("keep me", SZ))
        self.put(f"{path}\\Child", Deep=(7, DWORD))

    def value(self, path: str, name: str):
        try:
            with winreg.OpenKey(HKCU, f"{self.root}\\{path}") as key:
                return winreg.QueryValueEx(key, name)[0]
        except FileNotFoundError:
            return None

    def state(self) -> dict | None:
        return dump(self.root)

    # --- fake machine --------------------------------------------------
    def save_world(self, world: dict) -> None:
        (self.data / "world.json").write_text(json.dumps(world), encoding="utf-8")

    def world(self) -> dict:
        return json.loads((self.data / "world.json").read_text(encoding="utf-8-sig"))

    def run_ps(self, script: str) -> str:
        out = run_backend(FAKES.replace("__ROOT__", self.root) + script, self.data)
        self.assertIn("SANDBOX_CALLS=0 ", out, out)
        return out

    def undo_all(self) -> list[dict]:
        out = self.run_ps("$null = 0" + UNDO_ALL)
        found = re.search(r"^UNDO=(.*)$", out, re.M)
        self.assertIsNotNone(found, out)
        result = json.loads(found.group(1))
        return result if isinstance(result, list) else [result]


class RegistryRoundTrip(Sandboxed):
    GAME_MODE = "$null = Set-OptiGameModeSettings -GameMode $true -DisableGameBar $true -FocusAssist $true"
    VISUAL = "$null = Set-OptiVisualGaming"
    NEW_MASK = bytes([0x90, 0x12, 0x03, 0x80, 0x10, 0, 0, 0])

    def round_trip(self, apply: str, applied: dict) -> None:
        before = self.state()
        self.run_ps(apply)
        for (path, name), expected in applied.items():
            self.assertEqual(self.value(path, name), expected, f"{path}\\{name}")
        self.check_others_survived(before, self.state(), applied)
        for entry in self.undo_all():
            self.assertTrue(entry["ok"], entry)
            self.assertFalse(entry["partial"], entry)
        self.assertEqual(self.state(), before)

    def check_others_survived(self, before: dict, after: dict, applied: dict, path: str = "") -> None:
        changed = {(p, n) for p, n in applied}
        for name, value in before["values"].items():
            if (path, name) not in changed:
                self.assertEqual(after["values"].get(name), value, f"lost or changed: {path}\\{name}")
        for name, sub in before["keys"].items():
            self.assertIn(name, after["keys"], f"lost key: {path}\\{name}")
            self.check_others_survived(sub, after["keys"][name], applied, f"{path}\\{name}".lstrip("\\"))

    def game_mode_applied(self) -> dict:
        return {(GAMEBAR, "AutoGameModeEnabled"): 1, (GAMEBAR, "AllowAutoGameMode"): 1,
                (GAMEDVR, "AppCaptureEnabled"): 0, (CONFIGSTORE, "GameDVR_Enabled"): 0, (QUIET, "Enabled"): 1}

    def visual_applied(self) -> dict:
        return {(VISUALFX, "VisualFXSetting"): 2, (DESKTOP, "UserPreferencesMask"): self.NEW_MASK,
                (METRICS, "MinAnimate"): "0", (DESKTOP, "MenuShowDelay"): "0", (PERSONALIZE, "EnableTransparency"): 0}

    def test_game_mode_values_present(self) -> None:
        for path in (GAMEBAR, GAMEDVR, CONFIGSTORE, QUIET):
            self.busy(path)
        self.put(GAMEBAR, AutoGameModeEnabled=(0, DWORD), AllowAutoGameMode=(0, DWORD))
        self.put(GAMEDVR, AppCaptureEnabled=(1, DWORD))
        self.put(CONFIGSTORE, GameDVR_Enabled=(1, DWORD))
        self.put(QUIET, Enabled=(0, DWORD))
        self.round_trip(self.GAME_MODE, self.game_mode_applied())

    def test_game_mode_values_absent(self) -> None:
        for path in (GAMEBAR, GAMEDVR, CONFIGSTORE, QUIET):
            self.busy(path)
        self.round_trip(self.GAME_MODE, self.game_mode_applied())

    def test_game_mode_keys_absent(self) -> None:
        self.round_trip(self.GAME_MODE, self.game_mode_applied())

    def test_visual_values_present_and_zero(self) -> None:
        for path in (VISUALFX, DESKTOP, METRICS, PERSONALIZE):
            self.busy(path)
        self.put(VISUALFX, VisualFXSetting=(0, DWORD))
        self.put(DESKTOP, UserPreferencesMask=(bytes([0x9E, 0x3E, 7, 0x80, 0x12, 0, 0, 0]), BINARY), MenuShowDelay=("400", SZ))
        self.put(METRICS, MinAnimate=("1", SZ))
        self.put(PERSONALIZE, EnableTransparency=(1, DWORD), AppsUseLightTheme=(0, DWORD))
        self.round_trip(self.VISUAL, self.visual_applied())

    def test_visual_values_absent(self) -> None:
        for path in (VISUALFX, DESKTOP, METRICS, PERSONALIZE):
            self.busy(path)
        self.round_trip(self.VISUAL, self.visual_applied())

    def test_visual_keys_absent(self) -> None:
        self.round_trip(self.VISUAL, self.visual_applied())

    def test_startup_value_keeps_its_type_and_text(self) -> None:
        self.put(RUN, Tool=("%APPDATA%\\tool.exe -q", EXPAND), Other=("o.exe", SZ))
        before = self.state()
        self.run_ps(
            "function Global:Get-OptiStartupItems { @([pscustomobject]@{ Name = 'Tool';"
            " Hive = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run'; Command = 'expanded'; Protected = $false }) };"
            "function Global:Get-OptiRunKeyHandle { param($Hive, $Writable)"
            " $loc = Get-OptiRegLocation -Path $Hive; return $loc.Root.CreateSubKey($loc.Sub) };"
            "$null = Disable-OptiStartupItems -Items @(@{ Name = 'Tool'; Hive = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' })"
        )
        self.assertIsNone(self.value(RUN, "Tool"))
        self.assertTrue(self.undo_all()[0]["ok"])
        self.assertEqual(self.state(), before)


class MachineRoundTrip(Sandboxed):
    def static_dns(self) -> dict:
        found = {}
        for guid in (ETHERNET, WIFI, VIRTUAL):
            for stack in ("Tcpip", "Tcpip6"):
                raw = self.value(f"{SERVICES}\\{stack}\\Parameters\\Interfaces\\{guid}", "NameServer")
                found[guid, stack] = [x for x in re.split(r"[ ,;]+", raw or "") if x]
        return found

    def chosen_dns(self) -> None:
        # Ethernet on automatic; Wi-Fi with servers chosen by the user, IPv4 and IPv6.
        self.put(f"{SERVICES}\\Tcpip\\Parameters\\Interfaces\\{WIFI}", NameServer=("10.0.0.53,10.0.0.54", SZ))
        self.put(f"{SERVICES}\\Tcpip6\\Parameters\\Interfaces\\{WIFI}", NameServer=("fd00::53", SZ))
        self.put(f"{SERVICES}\\Tcpip\\Parameters\\Interfaces\\{VIRTUAL}", NameServer=("192.168.9.9", SZ))

    def test_dns_preset(self) -> None:
        self.chosen_dns()
        before = self.static_dns()
        self.run_ps("$null = Set-OptiDnsPreset -PresetId 'cloudflare'")
        after = self.static_dns()
        self.assertEqual(after[ETHERNET, "Tcpip"], ["1.1.1.1", "1.0.0.1"])
        self.assertEqual(after[WIFI, "Tcpip6"], ["fd00::53"])
        self.assertEqual(after[VIRTUAL, "Tcpip"], ["192.168.9.9"])
        entry = self.undo_all()[0]
        self.assertTrue(entry["ok"] and not entry["partial"], entry)
        self.assertEqual(self.static_dns(), before)

    def test_dns_back_to_automatic_preset(self) -> None:
        self.chosen_dns()
        before = self.static_dns()
        self.run_ps("$null = Set-OptiDnsPreset -PresetId 'dhcp'")
        self.assertEqual(self.static_dns()[WIFI, "Tcpip6"], [])
        self.assertTrue(self.undo_all()[0]["ok"])
        self.assertEqual(self.static_dns(), before)

    def test_dns_undo_that_fails_says_so(self) -> None:
        self.run_ps("$null = Set-OptiDnsPreset -PresetId 'quad9'")
        world = self.world()
        world["dnsBroken"] = True
        self.save_world(world)
        entry = self.undo_all()[0]
        self.assertFalse(entry["ok"], entry)
        self.assertIn("DNS (Ethernet)", entry["message"])

    def delayed(self) -> None:
        self.put(f"{SERVICES}\\SysMain", Start=(2, DWORD), DelayedAutostart=(1, DWORD))
        self.put(f"{SERVICES}\\DiagTrack", Start=(4, DWORD))

    def test_services_come_back(self) -> None:
        self.delayed()
        before, registry = self.world()["services"], self.state()
        self.run_ps("$null = Set-OptiGamingServices -DisableNames @('SysMain','DiagTrack')")
        self.assertEqual(self.world()["services"]["Child"]["Status"], "Stopped")
        self.put(f"{SERVICES}\\SysMain", DelayedAutostart=(0, DWORD))  # as if the change had dropped it
        entry = self.undo_all()[0]
        self.assertTrue(entry["ok"], entry)
        self.assertEqual(self.world()["services"], before)
        self.assertEqual(self.state(), registry)

    def test_services_undo_that_fails_says_so(self) -> None:
        self.delayed()
        self.run_ps("$null = Set-OptiGamingServices -DisableNames @('SysMain')")
        world = self.world()
        world["servicesBroken"] = True
        self.save_world(world)
        entry = self.undo_all()[0]
        self.assertFalse(entry["ok"], entry)
        self.assertIn("SysMain", entry["message"])

    def test_power_plan_and_processor_settings_come_back(self) -> None:
        self.busy(GRAPHICS)
        before_power, before = self.world()["power"], self.state()
        self.run_ps("$null = Set-OptiSoftPerfOs -EnableSoftOs $true -SetHags $true -HagsEnabled $true")
        self.assertEqual(self.value(GRAPHICS, "HwSchMode"), 2)
        self.assertEqual(self.value(GRAPHICS, "Untouched"), "keep me")
        self.assertEqual(self.value(f"{GRAPHICS}\\Child", "Deep"), 7)
        self.assertEqual(self.world()["power"]["schemes"][BALANCED], {PROC_MIN: 100, PROC_MAX: 100, BOOST: 2, ASPM: 0})
        # The plan changes between the change and the Undo: the values go back to the plan that was changed.
        self.run_ps("$null = Set-OptiPowerPlan -Profile 'high'")
        self.run_ps("$i = @(Get-OptiUndoList) | Where-Object { $_.name -eq 'softperf-os' };"
                    " $null = Invoke-OptiUndo -Id ([string]$i.id); Remove-Item -LiteralPath $i.path")
        power = self.world()["power"]
        self.assertEqual((power["active"], power["schemes"]), (HIGH, before_power["schemes"]))
        self.assertTrue(self.undo_all()[0]["ok"])  # the plan itself
        self.assertEqual(self.world()["power"], before_power)
        self.assertEqual(self.state(), before)  # HwSchMode was absent: removed again

    def test_hags_value_present(self) -> None:
        self.busy(GRAPHICS)
        self.put(GRAPHICS, HwSchMode=(1, DWORD))
        before = self.state()
        self.run_ps("$null = Set-OptiSoftPerfOs -EnableSoftOs $false -SetHags $true -HagsEnabled $true")
        self.assertTrue(self.undo_all()[0]["ok"])
        self.assertEqual(self.state(), before)


class OlderEntries(Sandboxed):
    def entry(self, name: str, data: str) -> None:
        self.run_ps(f"$null = New-OptiUndoSnapshot -Name '{name}' -Data {data}")

    def test_game_mode_entry_of_an_older_version(self) -> None:
        self.busy(GAMEBAR)
        self.busy(GAMEDVR)
        self.entry("gamemode", "@{ gameMode = 0; gameBar = 1; focusAssist = 0 }")
        entry = self.undo_all()[0]
        self.assertTrue(entry["ok"] and entry["partial"], entry)
        self.assertIn("GameDVR_Enabled", entry["message"])
        self.assertEqual((self.value(GAMEBAR, "AutoGameModeEnabled"), self.value(GAMEDVR, "AppCaptureEnabled")), (0, 1))
        self.assertEqual(self.value(GAMEBAR, "Untouched"), "keep me")
        self.assertEqual(self.value(f"{GAMEBAR}\\Child", "Deep"), 7)

    def test_visual_entry_of_an_older_version(self) -> None:
        self.entry("visual", "@{ visualFx = 1; animations = '1'; transparency = 1 }")
        entry = self.undo_all()[0]
        self.assertTrue(entry["ok"] and entry["partial"], entry)
        self.assertIn("UserPreferencesMask", entry["message"])
        self.assertEqual(self.value(VISUALFX, "VisualFXSetting"), 1)

    def test_dns_and_mmcs_entries_of_an_older_version(self) -> None:
        self.entry("network-dns", "@{ dnsAdapters = @(@{ index = 7; alias = 'Wi-Fi'; servers = @('10.0.0.1') }); preset = 'google' }")
        self.entry("priority-mmcs", "@{ SystemResponsiveness = 20; GamesGpuPriority = 8; GamesPriority = 2; GamesScheduling = 'Medium' }")
        results = {e["name"]: e for e in self.undo_all()}
        self.assertTrue(results["network-dns"]["ok"] and results["network-dns"]["partial"], results)
        self.assertTrue(results["priority-mmcs"]["ok"], results)
        self.assertEqual(self.value(MMCS, "SystemResponsiveness"), 20)
        self.assertEqual(self.value(f"{MMCS}\\Tasks\\Games", "Scheduling Category"), "Medium")

    def test_boost_undo_writes_nothing(self) -> None:
        before = self.state()
        self.entry("boost", "@{ suspended = @(); focusAssist = 1 }")
        entry = self.undo_all()[0]
        self.assertTrue(entry["partial"], entry)
        self.assertEqual(self.state(), before)


class NoRegistryKeyIsRecreated(unittest.TestCase):
    def test_new_item_only_creates_folders_and_files(self) -> None:
        """New-Item -Force on an existing registry key deletes its values and subkeys."""
        bad = []
        for path in list((ROOT / "modules").glob("*.ps1")) + list((ROOT / "api").glob("*.ps1")):
            for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
                code = line.split("#", 1)[0]
                if re.search(r"(?i)(?<![\w-])(New-Item|ni)(?![\w-])", code) and not re.search(
                        r"(?i)-ItemType\s+(Directory|File)\b", code):
                    bad.append(f"{path.name}:{number}")
        self.assertEqual(bad, [], "use Open-OptiRegKey (modules/Core.ps1) for registry keys")


if __name__ == "__main__":
    unittest.main()
