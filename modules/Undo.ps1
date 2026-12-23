# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Undo.ps1 — soft undo store under %LOCALAPPDATA%\SoftTunes\undo\

function Get-OptiUndoDir {
    $dir = Join-Path (Get-OptiDataDir) 'undo'
    Assert-OptiSafeUserPath -Path $dir
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    return $dir
}

$script:OptiUndoIdPattern = '^\d{8}_\d{6}_[\w\-]{1,200}$'

function Get-OptiUndoKeyPath {
    <#
      Public app: SOFTWARE\SoftTunes\Security. The "(Test)" variant has test-build.json next to
      the exe, above _internal (Program Files: only administrators can write there). It has its
      own key: uninstalling it removes that key, never the public one.
    #>
    $name = 'SoftTunes'
    $base = Get-OptiBaseDir
    if ((Split-Path $base -Leaf) -eq '_internal' -and
        (Test-Path -LiteralPath (Join-Path (Split-Path $base -Parent) 'test-build.json') -PathType Leaf)) {
        $name = 'SoftTunes (Test)'
    }
    return "SOFTWARE\$name\Security"
}

function Get-OptiUndoKey {
    <#
      Undo entries live in the user's data folder, which programs without admin rights
      can write to. Each entry is signed with a key that only administrators can read
      (HKLM\SOFTWARE\SoftTunes\Security), so a forged entry is never replayed as admin.
    #>
    if (-not (Test-OptiAdmin)) { return $null }
    if ($script:OptiUndoKeyCache) { return $script:OptiUndoKeyCache }
    $sub = Get-OptiUndoKeyPath
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine, [Microsoft.Win32.RegistryView]::Registry64)
    try {
        $sec = New-Object System.Security.AccessControl.RegistrySecurity
        $sec.SetAccessRuleProtection($true, $false)
        foreach ($sid in @('S-1-5-18', 'S-1-5-32-544')) {
            $id = New-Object System.Security.Principal.SecurityIdentifier($sid)
            $rule = New-Object System.Security.AccessControl.RegistryAccessRule(
                $id, [System.Security.AccessControl.RegistryRights]::FullControl,
                [System.Security.AccessControl.InheritanceFlags]::ContainerInherit,
                [System.Security.AccessControl.PropagationFlags]::None,
                [System.Security.AccessControl.AccessControlType]::Allow)
            $sec.AddAccessRule($rule)
        }
        $key = $base.CreateSubKey($sub, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree)
        try {
            $key.SetAccessControl($sec)
            $value = $key.GetValue('UndoKey')
            if (-not ($value -is [byte[]]) -or $value.Length -lt 32) {
                $value = New-Object byte[] 32
                $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
                try { $rng.GetBytes($value) } finally { $rng.Dispose() }
                $key.SetValue('UndoKey', $value, [Microsoft.Win32.RegistryValueKind]::Binary)
            }
            $script:OptiUndoKeyCache = [byte[]]$value
            return $script:OptiUndoKeyCache
        } finally { $key.Close() }
    } catch {
        return $null
    } finally { $base.Close() }
}

function Get-OptiUndoSignature {
    param([string]$Body)
    $key = Get-OptiUndoKey
    if (-not $key) { return $null }
    $hmac = New-Object System.Security.Cryptography.HMACSHA256 (, $key)
    try {
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($Body)
        return ([BitConverter]::ToString($hmac.ComputeHash($bytes)) -replace '-', '').ToLowerInvariant()
    } finally { $hmac.Dispose() }
}

function Test-OptiUndoSignature {
    param([string]$Body, [string]$Sig)
    if (-not $Body -or -not $Sig) { return $false }
    $expected = Get-OptiUndoSignature -Body $Body
    if (-not $expected -or $expected.Length -ne $Sig.Length) { return $false }
    $diff = 0
    for ($i = 0; $i -lt $expected.Length; $i++) { $diff = $diff -bor ([int][char]$expected[$i] -bxor [int][char]$Sig[$i]) }
    return ($diff -eq 0)
}

function New-OptiUndoSnapshot {
    param(
        [string]$Name,
        [hashtable]$Data
    )
    $dir = Get-OptiUndoDir
    $id = "{0}_{1}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'), ($Name -replace '[^\w\-]', '_')
    $path = Join-Path $dir ("$id.json")
    $payload = [ordered]@{
        id        = $id
        name      = $Name
        createdAt = (Get-Date).ToString('o')
        data      = $Data
    }
    $body = $payload | ConvertTo-Json -Depth 12 -Compress
    $envelope = [ordered]@{
        v    = 2
        body = $body
        sig  = (Get-OptiUndoSignature -Body $body)
    }
    $json = $envelope | ConvertTo-Json -Depth 3
    [System.IO.File]::WriteAllText($path, $json, [System.Text.UTF8Encoding]::new($false))
    return @{ id = $id; path = $path }
}

function Read-OptiUndoFile {
    param([System.IO.FileInfo]$File)
    $o = Get-Content -LiteralPath $File.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($o.v -eq 2 -and $o.body) {
        $snap = ([string]$o.body) | ConvertFrom-Json
        $valid = (Test-OptiUndoSignature -Body ([string]$o.body) -Sig ([string]$o.sig)) -and ([string]$snap.id -eq $File.BaseName)
        return @{ snap = $snap; valid = [bool]$valid }
    }
    return @{ snap = $o; valid = $false }
}

function Get-OptiUndoList {
    $dir = Get-OptiUndoDir
    $items = @()
    Get-ChildItem -LiteralPath $dir -Filter '*.json' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        ForEach-Object {
            try {
                $r = Read-OptiUndoFile -File $_
                $o = $r.snap
                $summary = ''
                if ($null -ne $o.data) {
                    $keys = @($o.data.PSObject.Properties.Name | Select-Object -First 6)
                    if ($keys.Count -gt 0) { $summary = ($keys -join ', ') }
                }
                $items += @{
                    id        = $o.id
                    name      = $o.name
                    createdAt = $o.createdAt
                    path      = $_.FullName
                    summary   = $summary
                    valid     = $r.valid
                }
            } catch { }
        }
    return $items
}

function Get-OptiUndoSnapshot {
    param([string]$Id)
    if (-not $Id -or $Id -notmatch $script:OptiUndoIdPattern) { return $null }
    $dir = Get-OptiUndoDir
    $path = Join-Path $dir ("$Id.json")
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $r = Read-OptiUndoFile -File (Get-Item -LiteralPath $path -Force)
    if (-not $r.valid) { return @{ invalid = $true } }
    return $r.snap
}

function Test-OptiUndoStartupData {
    param($Data)
    $runKeys = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
    )
    if ($Data.hive -and ($runKeys -notcontains [string]$Data.hive)) { return $false }
    if ($Data.folderFile -or $Data.folderDest) {
        $startupDir = [Environment]::GetFolderPath('Startup')
        $bakDir = Join-Path (Get-OptiDataDir) 'startup-disabled'
        $src = [IO.Path]::GetFullPath([string]$Data.folderFile)
        $dest = [IO.Path]::GetFullPath([string]$Data.folderDest)
        if ([IO.Path]::GetDirectoryName($src) -ine [IO.Path]::GetFullPath($bakDir)) { return $false }
        if (-not $startupDir -or [IO.Path]::GetDirectoryName($dest) -ine [IO.Path]::GetFullPath($startupDir)) { return $false }
        if ([IO.Path]::GetFileName($src) -ine [IO.Path]::GetFileName($dest)) { return $false }
        Assert-OptiSafeUserPath -Path $src
        Assert-OptiSafeUserPath -Path $dest
    }
    return $true
}

function Invoke-OptiUndo {
    param(
        [string]$Id,
        [string]$LogPath
    )
    $snap = Get-OptiUndoSnapshot -Id $Id
    if (-not $snap) { return @{ Success = $false; Message = "Snapshot introuvable: $Id" } }
    if ($snap -is [hashtable] -and $snap.invalid) {
        return @{
            Success   = $false
            Message   = "This entry was saved by a version before 2.1.0 or was modified: for security it is not replayed ($Id)."
            MessageFr = "Cette entrée a été enregistrée par une version antérieure à 2.1.0 ou a été modifiée : par sécurité, elle n'est pas rejouée ($Id)."
        }
    }

    $kind = [string]$snap.name
    $data = $snap.data
    $restored = @()

    switch -Wildcard ($kind) {
        'power*' {
            if ([string]$data.activeScheme -match '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
                powercfg /setactive ([string]$data.activeScheme) 2>$null
                $restored += "power:$($data.activeScheme)"
            }
        }
        'visual*' {
            if ($data.visualFx) {
                Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -Name 'VisualFXSetting' -Value ([int]$data.visualFx) -ErrorAction SilentlyContinue
                $restored += 'visualFx'
            }
            if ($null -ne $data.animations) {
                Set-ItemProperty -Path 'HKCU:\Control Panel\Desktop\WindowMetrics' -Name 'MinAnimate' -Value ([string]$data.animations) -ErrorAction SilentlyContinue
                $restored += 'animations'
            }
            if ($null -ne $data.transparency) {
                Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name 'EnableTransparency' -Value ([int]$data.transparency) -ErrorAction SilentlyContinue
                $restored += 'transparency'
            }
        }
        'network*' {
            if ($data.dnsAdapters) {
                foreach ($a in @($data.dnsAdapters)) {
                    try {
                        Set-DnsClientServerAddress -InterfaceIndex ([int]$a.index) -ResetServerAddresses -ErrorAction SilentlyContinue
                        $restored += "dns:$($a.index)"
                    } catch { }
                }
            }
        }
        'services*' {
            $allowed = @(Get-OptiGamingServices | ForEach-Object { [string]$_.Name })
            foreach ($s in @($data.services)) {
                if ($allowed -notcontains [string]$s.Name -or [string]$s.Name -notmatch '^[A-Za-z0-9_.\-]{1,80}$') { continue }
                if (@('Automatic', 'Manual', 'Disabled') -notcontains [string]$s.StartType) { continue }
                try {
                    Set-Service -Name $s.Name -StartupType $s.StartType -ErrorAction SilentlyContinue
                    if ($s.Status -eq 'Running') { Start-Service -Name $s.Name -ErrorAction SilentlyContinue }
                    elseif ($s.Status -eq 'Stopped') { Stop-Service -Name $s.Name -Force -ErrorAction SilentlyContinue }
                    $restored += "svc:$($s.Name)"
                } catch { }
            }
        }
        'boost*' {
            $noted = @()
            foreach ($p in @($data.suspended)) {
                try {
                    $proc = Get-Process -Id ([int]$p.Id) -ErrorAction SilentlyContinue
                    if ($proc) { $noted += "seen:$($p.Name)" }
                    else { $noted += "gone:$($p.Name)" }
                } catch { }
            }
            if ($data.focusAssist) {
                Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\CloudStore\Store\DefaultAccount' -Name 'OptiFocusPrev' -Value ([string]$data.focusAssist) -ErrorAction SilentlyContinue
            }
            Write-OptiLog -Message ("Undo boost partial: {0}" -f ($noted -join ', ')) -LogPath $LogPath -Level WARN
            return @{
                Success = $true
                Partial = $true
                Message = 'Undo boost partiel: overlays non relancés automatiquement'
                Restored = $noted
                Id = $Id
            }
        }
        'gamemode*' {
            if ($null -ne $data.gameMode) {
                New-Item -Path 'HKCU:\Software\Microsoft\GameBar' -Force -ErrorAction SilentlyContinue | Out-Null
                Set-ItemProperty -Path 'HKCU:\Software\Microsoft\GameBar' -Name 'AutoGameModeEnabled' -Value ([int]$data.gameMode) -ErrorAction SilentlyContinue
                $restored += 'gameMode'
            }
            if ($null -ne $data.gameBar) {
                Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR' -Name 'AppCaptureEnabled' -Value ([int]$data.gameBar) -ErrorAction SilentlyContinue
                $restored += 'gameBar'
            }
        }
        'softperf*' {
            $restored += @(Restore-OptiSoftPerfFromData -Data $data -LogPath $LogPath)
        }
        'softoc*' {
            if (Get-Command Restore-OptiSoftOcFromData -ErrorAction SilentlyContinue) {
                $restored += @(Restore-OptiSoftOcFromData -Data $data -LogPath $LogPath)
            }
        }
        'startup*' {
            if (-not (Test-OptiUndoStartupData -Data $data)) {
                return @{ Success = $false; Message = "Snapshot refusé: $Id"; Restored = @(); Id = $Id }
            }
            if ($data.hive -and $data.name -and $null -ne $data.command) {
                try {
                    Set-OptiRunValue -Hive ([string]$data.hive) -Name ([string]$data.name) -Command ([string]$data.command)
                    $restored += "startup:$($data.name)"
                } catch {
                    Write-OptiLog -Message ("Undo startup fail: {0}" -f $_.Exception.Message) -LogPath $LogPath -Level WARN
                }
            }
            if ($data.folderFile -and $data.folderDest) {
                try {
                    $src = [string]$data.folderFile
                    $dest = [string]$data.folderDest
                    if ((Test-Path -LiteralPath $src) -and -not (Test-Path -LiteralPath $dest)) {
                        Move-Item -LiteralPath $src -Destination $dest -Force -ErrorAction Stop
                        $restored += 'startupFolder'
                    }
                } catch { }
            }
        }
        'priority-mmcs*' {
            $path = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile'
            $games = Join-Path $path 'Tasks\Games'
            if ($null -ne $data.SystemResponsiveness) {
                try {
                    if (-not (Test-Path $path)) { New-Item -Path $path -Force | Out-Null }
                    Set-ItemProperty -Path $path -Name 'SystemResponsiveness' -Value ([int]$data.SystemResponsiveness) -Type DWord -ErrorAction Stop
                    $restored += 'SystemResponsiveness'
                } catch {
                    Write-OptiLog -Message ("Undo MMCS fail: {0}" -f $_.Exception.Message) -LogPath $LogPath -Level WARN
                }
            }
            try {
                if (-not (Test-Path $games)) { New-Item -Path $games -Force | Out-Null }
                if ($null -ne $data.GamesGpuPriority) {
                    Set-ItemProperty -Path $games -Name 'GPU Priority' -Value ([int]$data.GamesGpuPriority) -Type DWord -ErrorAction SilentlyContinue
                    $restored += 'GamesGpuPriority'
                }
                if ($null -ne $data.GamesPriority) {
                    Set-ItemProperty -Path $games -Name 'Priority' -Value ([int]$data.GamesPriority) -Type DWord -ErrorAction SilentlyContinue
                    $restored += 'GamesPriority'
                }
                if ($null -ne $data.GamesScheduling -and [string]$data.GamesScheduling -ne '') {
                    Set-ItemProperty -Path $games -Name 'Scheduling Category' -Value ([string]$data.GamesScheduling) -ErrorAction SilentlyContinue
                    $restored += 'GamesScheduling'
                }
            } catch {
                Write-OptiLog -Message ("Undo MMCS Games fail: {0}" -f $_.Exception.Message) -LogPath $LogPath -Level WARN
            }
        }
        default {
            Write-OptiLog -Message "Undo kind non gere: $kind" -LogPath $LogPath -Level WARN
            return @{ Success = $false; Message = "Undo non géré pour: $kind"; Restored = @(); Id = $Id }
        }
    }

    Write-OptiLog -Message ("Undo ${Id}: {0}" -f ($restored -join ', ')) -LogPath $LogPath -Level OK
    return @{ Success = $true; Message = "Annulation appliquée"; Restored = $restored; Id = $Id }
}
