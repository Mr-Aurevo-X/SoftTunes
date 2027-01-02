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

# The registry values each change writes. Undo restores these only.
$script:OptiRegSpecs = @{
    gamemode = @(
        @{ id = 'AutoGameModeEnabled'; path = 'HKCU:\Software\Microsoft\GameBar'; name = 'AutoGameModeEnabled' }
        @{ id = 'AllowAutoGameMode'; path = 'HKCU:\Software\Microsoft\GameBar'; name = 'AllowAutoGameMode' }
        @{ id = 'AppCaptureEnabled'; path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR'; name = 'AppCaptureEnabled' }
        @{ id = 'GameDVR_Enabled'; path = 'HKCU:\System\GameConfigStore'; name = 'GameDVR_Enabled' }
        @{ id = 'FocusAssist'; path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\QuietHours'; name = 'Enabled' }
    )
    visual = @(
        @{ id = 'VisualFXSetting'; group = 'effects'; kind = 'DWord'; gaming = 2; name = 'VisualFXSetting'
           path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' }
        @{ id = 'UserPreferencesMask'; group = 'effects'; kind = 'Binary'; name = 'UserPreferencesMask'
           gaming = [byte[]](0x90, 0x12, 0x03, 0x80, 0x10, 0x00, 0x00, 0x00); path = 'HKCU:\Control Panel\Desktop' }
        @{ id = 'MinAnimate'; group = 'animations'; kind = 'String'; gaming = '0'; name = 'MinAnimate'
           path = 'HKCU:\Control Panel\Desktop\WindowMetrics' }
        @{ id = 'MenuShowDelay'; group = 'animations'; kind = 'String'; gaming = '0'; name = 'MenuShowDelay'
           path = 'HKCU:\Control Panel\Desktop' }
        @{ id = 'EnableTransparency'; group = 'transparency'; kind = 'DWord'; gaming = 0; name = 'EnableTransparency'
           path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' }
    )
}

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
                    $keys = @($o.data.PSObject.Properties.Name | Where-Object { $_ -ne 'values' } | Select-Object -First 6)
                    if ($keys.Count -eq 0 -and $o.data.values) { $keys = @($o.data.values.PSObject.Properties.Name) }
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

function Set-OptiUndoValue {
    <# Older entries hold plain values: write one, then read it back. #>
    param([string]$Path, [string]$Name, $Value, [string]$Kind)
    $null = Set-OptiRegValue -Path $Path -Name $Name -Value $Value -Kind $Kind
    return (Test-OptiRegState -Path $Path -Name $Name -State @{ exists = $true; kind = $Kind; value = $Value })
}

function Invoke-OptiUndo {
    <#
      Success only when what is read back is what was there before; otherwise the message
      names what could not be put back.
    #>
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
    $failed = @()      # read back: not as before
    $missing = @()     # older entry: never recorded
    $oldDns = $false

    switch -Wildcard ($kind) {
        'power*' {
            $guid = [string]$data.activeScheme
            if ($guid -match '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
                powercfg /setactive $guid 2>$null
            }
            if (-not $guid -or (Get-OptiActiveSchemeGuid) -ne $guid) { $failed += 'powercfg' }
        }
        'visual*' {
            if ($data.values) {
                $failed += @(Restore-OptiRegSnapshot -Specs $script:OptiRegSpecs.visual -Values $data.values)
            } else {
                $old = @{ VisualFXSetting = $data.visualFx; MinAnimate = $data.animations; EnableTransparency = $data.transparency }
                foreach ($s in $script:OptiRegSpecs.visual) {
                    $value = $old[$s.id]
                    # 0 was also written when VisualFXSetting was absent: not replayed, as before.
                    if ($null -eq $value -or ($s.id -eq 'VisualFXSetting' -and -not $value)) { $missing += $s.id }
                    elseif (-not (Set-OptiUndoValue -Path $s.path -Name $s.name -Value $value -Kind $s.kind)) { $failed += $s.id }
                }
            }
        }
        'network*' {
            if ($data.adapters) {
                $failed += @(Restore-OptiDnsState -Adapters $data.adapters)
            } elseif ($data.dnsAdapters) {
                $oldDns = $true
                foreach ($a in @($data.dnsAdapters)) {
                    try {
                        Set-DnsClientServerAddress -InterfaceIndex ([int]$a.index) -ResetServerAddresses -ErrorAction Stop
                    } catch { $failed += "DNS ($($a.alias))" }
                }
            }
        }
        'services*' {
            $allowed = @(Get-OptiGamingServices | ForEach-Object { [string]$_.Name })
            foreach ($s in @($data.services)) {
                $name = [string]$s.Name
                if ($allowed -notcontains $name -or $name -notmatch '^[A-Za-z0-9_.\-]{1,80}$' -or
                    @('Automatic', 'Manual', 'Disabled') -notcontains [string]$s.StartType -or
                    -not (Restore-OptiService -Saved $s)) { $failed += "service $name" }
            }
        }
        'boost*' {
            # Closed programs are not started again: they would run with administrator rights.
            $noted = @()
            foreach ($p in @($data.suspended)) {
                try {
                    $proc = Get-Process -Id ([int]$p.Id) -ErrorAction SilentlyContinue
                    if ($proc) { $noted += "seen:$($p.Name)" }
                    else { $noted += "gone:$($p.Name)" }
                } catch { }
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
            if ($data.values) {
                $failed += @(Restore-OptiRegSnapshot -Specs $script:OptiRegSpecs.gamemode -Values $data.values)
            } else {
                $old = @{ AutoGameModeEnabled = $data.gameMode; AppCaptureEnabled = $data.gameBar }
                foreach ($s in $script:OptiRegSpecs.gamemode) {
                    if ($null -eq $old[$s.id]) { $missing += $s.id }
                    elseif (-not (Set-OptiUndoValue -Path $s.path -Name $s.name -Value ([int]$old[$s.id]) -Kind 'DWord')) { $failed += $s.id }
                }
            }
        }
        'softperf*' {
            $failed += @(Restore-OptiSoftPerfFromData -Data $data -LogPath $LogPath)
            # Older versions could not read the boost mode, which Windows hides.
            if ($kind -eq 'softperf-os' -and -not $data.scheme -and $null -eq $data.boostModeAc) { $missing += 'boostModeAc' }
        }
        'softoc*' {
            $failed += @(Restore-OptiSoftOcFromData -Data $data -LogPath $LogPath)
        }
        'startup*' {
            if (-not (Test-OptiUndoStartupData -Data $data)) {
                return @{ Success = $false; Message = "Snapshot refusé: $Id"; Restored = @(); Id = $Id }
            }
            if ($data.hive -and $data.name -and $null -ne $data.command) {
                if ($data.values) {
                    $spec = @{ id = 'run'; path = [string]$data.hive; name = [string]$data.name }
                    if (@(Restore-OptiRegSnapshot -Specs @($spec) -Values $data.values).Count) { $failed += "Run\$($data.name)" }
                } else {
                    try {
                        Set-OptiRunValue -Hive ([string]$data.hive) -Name ([string]$data.name) -Command ([string]$data.command)
                    } catch {
                        $failed += "Run\$($data.name)"
                        Write-OptiLog -Message ("Undo startup fail: {0}" -f $_.Exception.Message) -LogPath $LogPath -Level WARN
                    }
                }
            }
            if ($data.folderFile -and $data.folderDest) {
                $src = [string]$data.folderFile
                $dest = [string]$data.folderDest
                try {
                    if ((Test-Path -LiteralPath $src) -and -not (Test-Path -LiteralPath $dest)) {
                        Move-Item -LiteralPath $src -Destination $dest -Force -ErrorAction Stop
                    }
                } catch { }
                if ((Test-Path -LiteralPath $src) -or -not (Test-Path -LiteralPath $dest)) { $failed += [IO.Path]::GetFileName($dest) }
            }
        }
        'priority-mmcs*' {
            $path = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile'
            $games = "$path\Tasks\Games"
            foreach ($v in @(
                    @($path, 'SystemResponsiveness', $data.SystemResponsiveness, 'DWord'),
                    @($games, 'GPU Priority', $data.GamesGpuPriority, 'DWord'),
                    @($games, 'Priority', $data.GamesPriority, 'DWord'),
                    @($games, 'Scheduling Category', $data.GamesScheduling, 'String'))) {
                if ($null -eq $v[2] -or [string]$v[2] -eq '') { continue }
                if (-not (Set-OptiUndoValue -Path $v[0] -Name $v[1] -Value $v[2] -Kind $v[3])) { $failed += $v[1] }
            }
        }
        default {
            Write-OptiLog -Message "Undo kind non gere: $kind" -LogPath $LogPath -Level WARN
            return @{ Success = $false; Message = "Undo non géré pour: $kind"; Restored = @(); Id = $Id }
        }
    }

    if ($failed.Count -gt 0) {
        $list = $failed -join ', '
        Write-OptiLog -Message ("Undo ${Id} incomplete: {0}" -f $list) -LogPath $LogPath -Level WARN
        return @{
            Success   = $false
            Message   = "Undo incomplete, not restored: $list"
            MessageFr = "Annulation incomplète, non remis : $list"
            Failed    = $failed
            Id        = $Id
        }
    }
    Write-OptiLog -Message "Undo ${Id}" -LogPath $LogPath -Level OK
    if ($oldDns) {
        return @{
            Success   = $true
            Partial   = $true
            Message   = "Undo applied: DNS set back to automatic (this older entry had not recorded your servers)"
            MessageFr = "Annulation appliquée : DNS remis en automatique (cette ancienne entrée n'avait pas enregistré vos serveurs)"
            Id        = $Id
        }
    }
    if ($missing.Count -gt 0) {
        $list = $missing -join ', '
        return @{
            Success   = $true
            Partial   = $true
            Message   = "Undo applied, except $list (this older entry had not recorded it)"
            MessageFr = "Annulation appliquée, sauf $list (cette ancienne entrée ne l'avait pas enregistré)"
            Id        = $Id
        }
    }
    return @{ Success = $true; Message = "Annulation appliquée"; Id = $Id }
}
