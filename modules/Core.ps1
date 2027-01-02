# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Core.ps1 — root, log, progress, list helpers

function Get-OptiBaseDir {
    if ($Global:OptiRoot -and (Test-Path -LiteralPath $Global:OptiRoot)) {
        return $Global:OptiRoot
    }
    if ($PSScriptRoot -and (Split-Path $PSScriptRoot -Leaf) -eq 'modules') {
        return (Split-Path $PSScriptRoot -Parent)
    }
    if ($PSScriptRoot -and (Split-Path $PSScriptRoot -Leaf) -eq 'api') {
        return (Split-Path $PSScriptRoot -Parent)
    }
    if ($PSScriptRoot) { return $PSScriptRoot }
    return (Get-Location).Path
}

function Test-OptiAdmin {
    try {
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        $p = New-Object Security.Principal.WindowsPrincipal($id)
        return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch { return $false }
}

function Format-OptiSize {
    param([long]$Bytes)
    if ($null -eq $Bytes) { $Bytes = 0 }
    if ($Bytes -lt 1KB) { return "$Bytes B" }
    if ($Bytes -lt 1MB) { return "{0:N1} KB" -f ($Bytes / 1KB) }
    if ($Bytes -lt 1GB) { return "{0:N1} MB" -f ($Bytes / 1MB) }
    return "{0:N2} GB" -f ($Bytes / 1GB)
}

function Write-OptiLog {
    param(
        [string]$Message,
        [string]$LogPath,
        [ValidateSet('INFO', 'WARN', 'ERROR', 'SKIP', 'OK')]
        [string]$Level = 'INFO'
    )
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    if ($LogPath) {
        Add-Content -LiteralPath $LogPath -Value $line -Encoding UTF8 -ErrorAction SilentlyContinue
    }
}

function Get-OptiPathSizeBytes {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return 0L }
    try {
        $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
        if (-not $item.PSIsContainer) { return [long]$item.Length }
        $sum = [long]0
        Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue |
            ForEach-Object { $sum += $_.Length }
        return $sum
    } catch { return 0L }
}

function Get-OptiListLines {
    param(
        [string]$RelativeName,
        [string]$BaseDir = $(Get-OptiBaseDir)
    )
    $file = Join-Path $BaseDir (Join-Path 'lists' $RelativeName)
    if (-not (Test-Path -LiteralPath $file)) { return @() }
    Get-Content -LiteralPath $file -Encoding UTF8 -ErrorAction SilentlyContinue |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ -and $_ -notmatch '^\s*#' }
}

# Registry. Never New-Item -Force on a key: when it exists, it is deleted and created
# again, and all its values and subkeys are lost.

function Get-OptiRegLocation {
    param([Parameter(Mandatory = $true)][string]$Path)
    if ($Path -match '^HKCU:\\(.+)$') { return @{ Root = [Microsoft.Win32.Registry]::CurrentUser; Sub = $Matches[1] } }
    if ($Path -match '^HKLM:\\(.+)$') { return @{ Root = [Microsoft.Win32.Registry]::LocalMachine; Sub = $Matches[1] } }
    throw "Registry path refused: $Path"
}

function Open-OptiRegKey {
    <# The one way to create a key: an existing key is opened as it is. The caller closes it. #>
    param([Parameter(Mandatory = $true)][string]$Path)
    $loc = Get-OptiRegLocation -Path $Path
    return $loc.Root.CreateSubKey($loc.Sub)
}

function Set-OptiRegValue {
    param([string]$Path, [string]$Name, $Value, [string]$Kind = 'DWord')
    try {
        # Plain assignments: an array returned by a pipeline or a switch loses its type.
        if ($Kind -eq 'DWord') { $typed = [int]$Value }
        elseif ($Kind -eq 'QWord') { $typed = [long]$Value }
        elseif ($Kind -eq 'MultiString') { $typed = [string[]]@($Value) }
        elseif ($Kind -eq 'String' -or $Kind -eq 'ExpandString') { $typed = [string]$Value }
        else { $typed = [byte[]]@($Value | Where-Object { $null -ne $_ }) }
        $key = Open-OptiRegKey -Path $Path
        try { $key.SetValue($Name, $typed, [Microsoft.Win32.RegistryValueKind]$Kind) } finally { $key.Close() }
        return $true
    } catch { return $false }
}

function Get-OptiRegState {
    <# Exact state of one value: present or not, type, raw data, and how many keys of its path are missing. #>
    param([string]$Path, [string]$Name)
    $loc = Get-OptiRegLocation -Path $Path
    $key = $loc.Root.OpenSubKey($loc.Sub)
    if (-not $key) {
        $missing = 0
        $sub = $loc.Sub
        while ($sub) {
            $parent = $loc.Root.OpenSubKey($sub)
            if ($parent) { $parent.Close(); break }
            $missing++
            $sub = $sub -replace '\\?[^\\]+$', ''
        }
        return @{ exists = $false; missingKeys = $missing }
    }
    try {
        if ($key.GetValueNames() -notcontains $Name) { return @{ exists = $false; missingKeys = 0 } }
        return @{
            exists      = $true
            missingKeys = 0
            kind        = [string]$key.GetValueKind($Name)
            value       = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        }
    } finally { $key.Close() }
}

function Test-OptiRegState {
    param([string]$Path, [string]$Name, $State)
    try { $now = Get-OptiRegState -Path $Path -Name $Name } catch { return $false }
    if (-not $State.exists) { return (-not $now.exists) }
    return ($now.exists -and $now.kind -eq [string]$State.kind -and (@($now.value) -join "`0") -ceq (@($State.value) -join "`0"))
}

function Get-OptiRegSnapshot {
    <# State of the listed values before a change. A spec is @{ id; path; name }. #>
    param([object[]]$Specs)
    $values = @{}
    foreach ($s in $Specs) { $values[$s.id] = Get-OptiRegState -Path $s.path -Name $s.name }
    return $values
}

function Restore-OptiRegSnapshot {
    <#
      Puts each value back (or removes it), removes the keys the change had created while
      they hold nothing else, then reads everything again. Returns the ids not as before.
      Paths come from the specs of the code, never from the entry.
    #>
    param([object[]]$Specs, $Values)
    $saved = @($Specs | Where-Object { $null -ne $Values.($_.id) })
    foreach ($s in $saved) {
        $state = $Values.($s.id)
        if ($state.exists) {
            $null = Set-OptiRegValue -Path $s.path -Name $s.name -Value $state.value -Kind ([string]$state.kind)
            continue
        }
        try {
            $loc = Get-OptiRegLocation -Path $s.path
            $key = $loc.Root.OpenSubKey($loc.Sub, $true)
            if ($key) { try { $key.DeleteValue($s.name, $false) } finally { $key.Close() } }
        } catch { }
    }
    foreach ($s in $saved) {
        try {
            $loc = Get-OptiRegLocation -Path $s.path
            $sub = $loc.Sub
            for ($i = 0; $i -lt [int]$Values.($s.id).missingKeys -and $sub; $i++) {
                $key = $loc.Root.OpenSubKey($sub)
                if ($key) {
                    $empty = ($key.ValueCount -eq 0 -and $key.SubKeyCount -eq 0)
                    $key.Close()
                    if (-not $empty) { break }
                    $loc.Root.DeleteSubKey($sub, $false)
                }
                $sub = $sub -replace '\\?[^\\]+$', ''
            }
        } catch { }
    }
    foreach ($s in $saved) {
        if (-not (Test-OptiRegState -Path $s.path -Name $s.name -State $Values.($s.id))) { $s.id }
    }
}

function Get-OptiUserProfileDir {
    $profileDir = [Environment]::GetFolderPath('UserProfile')
    if (-not $profileDir) { return $null }
    return ([IO.Path]::GetFullPath($profileDir)).TrimEnd('\')
}

function Assert-OptiSafeUserPath {
    <#
      Elevated, SoftTunes writes and deletes in folders the signed-in user can change.
      Refuse a path outside the user profile, or one that goes through a junction or
      a symbolic link, so a standard program cannot redirect an admin write elsewhere.
    #>
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-OptiAdmin)) { return }
    $full = ([IO.Path]::GetFullPath($Path)).TrimEnd('\')
    $profileDir = Get-OptiUserProfileDir
    if (-not $profileDir -or -not $full.StartsWith($profileDir + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Path refused (outside the user profile): $full"
    }
    $cur = $full
    while ($cur -and $cur.Length -gt $profileDir.Length) {
        if (Test-Path -LiteralPath $cur) {
            $item = Get-Item -LiteralPath $cur -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Path refused (link or junction): $cur"
            }
        }
        $cur = [IO.Path]::GetDirectoryName($cur)
    }
}

function Get-OptiDataDir {
    $dir = $Global:OptiDataDir
    if (-not $dir) { $dir = $env:OPTI_DATA_DIR }
    if (-not $dir) { $dir = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'SoftTunes' }
    $dir = [IO.Path]::GetFullPath($dir)
    Assert-OptiSafeUserPath -Path $dir
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    return $dir
}

function Get-OptiSessionLogPath {
    param([string]$BaseDir = $(Get-OptiDataDir))
    $logsDir = Join-Path $BaseDir 'logs'
    if (-not (Test-Path $logsDir)) { New-Item -ItemType Directory -Path $logsDir -Force | Out-Null }
    Assert-OptiSafeUserPath -Path $logsDir
    $marker = Join-Path $logsDir 'current-session.logpath'
    if (Test-Path -LiteralPath $marker) {
        $existing = ([string](Get-Content -LiteralPath $marker -Raw -ErrorAction SilentlyContinue)).Trim()
        $leaf = if ($existing) { [IO.Path]::GetFileName($existing) } else { '' }
        $sameDir = $existing -and ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($existing)) -ieq [IO.Path]::GetFullPath($logsDir))
        if ($sameDir -and $leaf -match '^opti-\d{8}_\d{6}\.log$' -and (Test-Path -LiteralPath $existing -PathType Leaf)) {
            Assert-OptiSafeUserPath -Path $existing
            return $existing
        }
    }
    $path = Join-Path $logsDir ("opti-{0}.log" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
    '' | Set-Content -LiteralPath $path -Encoding UTF8
    Set-Content -LiteralPath $marker -Value $path -Encoding UTF8
    return $path
}

function Get-OptiProgressPath {
    param([string]$BaseDir = $(Get-OptiDataDir))
    $logsDir = Join-Path $BaseDir 'logs'
    if (-not (Test-Path $logsDir)) { New-Item -ItemType Directory -Path $logsDir -Force | Out-Null }
    Join-Path $logsDir 'job-progress.json'
}

function Write-OptiProgress {
    param(
        [int]$Percent = 0,
        [string]$Phase = '',
        [string]$Detail = '',
        [bool]$Done = $false,
        [string]$ErrorMessage = $null
    )
    $Path = $Global:OptiProgressPath
    if (-not $Path) { return }
    $obj = [ordered]@{
        percent   = [Math]::Max(0, [Math]::Min(100, [int]$Percent))
        phase     = [string]$Phase
        detail    = [string]$Detail
        done      = [bool]$Done
        error     = $ErrorMessage
        updatedAt = (Get-Date).ToString('o')
    }
    try {
        $json = ($obj | ConvertTo-Json -Compress)
        [System.IO.File]::WriteAllText($Path, $json, [System.Text.UTF8Encoding]::new($false))
    } catch { }
}
