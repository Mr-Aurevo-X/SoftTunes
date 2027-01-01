# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Cleanup.ps1 — gaming caches (GPU / launchers)

function Get-OptiSteamRoot {
    # Read only. Written by Steam with forward slashes: c:/program files (x86)/steam
    try {
        return [string](Get-ItemProperty -LiteralPath 'HKCU:\Software\Valve\Steam' -Name SteamPath -ErrorAction Stop).SteamPath
    } catch { return '' }
}

function Assert-OptiSteamShaderPath {
    <#
      Steam libraries are outside the user profile, and their list comes from files and
      registry values any program can change. So only <drive>:\<library>\steamapps\shadercache
      is accepted, with no junction or symbolic link anywhere on the way.
    #>
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path) -or $Path -notmatch '^[A-Za-z]:[\\/]') {
        throw "Path refused (not a Steam shader cache): $Path"
    }
    $full = ([IO.Path]::GetFullPath($Path)).TrimEnd('\')
    if ($full -notmatch '^[A-Za-z]:\\[^\\:]+(\\[^\\:]+)*\\steamapps\\shadercache$') {
        throw "Path refused (not a Steam shader cache): $full"
    }
    $cur = $full
    while ($cur) {
        if (Test-Path -LiteralPath $cur) {
            $item = Get-Item -LiteralPath $cur -Force -ErrorAction Stop
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Path refused (link or junction): $cur"
            }
        }
        $cur = [IO.Path]::GetDirectoryName($cur)
        if ($cur -and $cur.Length -le 3) { break }
    }
}

function Get-OptiSteamShaderPaths {
    # Shader cache of every Steam library (libraryfolders.vdf), then of the Steam folder itself.
    $root = Get-OptiSteamRoot
    if ([string]::IsNullOrWhiteSpace($root)) { return @() }
    $libraries = @()
    try {
        $vdf = Join-Path $root 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf -PathType Leaf) {
            foreach ($line in @(Get-Content -LiteralPath $vdf -Encoding UTF8 -ErrorAction Stop)) {
                # "path" "D:\\Library", or "1" "D:\\Library" in older Steam versions
                if ($line -match '^\s*"(?:path|\d+)"\s+"([A-Za-z]:[^"]*)"') {
                    $libraries += $Matches[1].Replace('\\', '\')
                }
            }
        }
    } catch { }
    $paths = @()
    foreach ($library in @($libraries + $root)) {
        try {
            $path = $library.TrimEnd('\', '/') + '\steamapps\shadercache'
            Assert-OptiSteamShaderPath -Path $path
            $path = [IO.Path]::GetFullPath($path)
            if ($paths -notcontains $path) { $paths += $path }
        } catch { }
    }
    return $paths
}

function Get-OptiCleanupTargets {
    $local = [Environment]::GetFolderPath('LocalApplicationData')
    $roaming = [Environment]::GetFolderPath('ApplicationData')
    $targets = @(
        @{ id = 'nvidia_dx'; name = 'NVIDIA DXCache'; path = (Join-Path $local 'NVIDIA\DXCache'); risk = 'safe' }
        @{ id = 'nvidia_gl'; name = 'NVIDIA GLCache'; path = (Join-Path $local 'NVIDIA\GLCache'); risk = 'safe' }
        @{ id = 'amd_dx'; name = 'AMD DXCache'; path = (Join-Path $local 'AMD\DxCache'); risk = 'safe' }
        @{ id = 'amd_gl'; name = 'AMD GLCache'; path = (Join-Path $local 'AMD\GLCache'); risk = 'safe' }
        @{ id = 'intel_shader'; name = 'Intel Shader Cache'; path = (Join-Path $local 'Intel\ShaderCache'); risk = 'safe' }
        @{ id = 'd3ds_shader'; name = 'D3DSCache'; path = (Join-Path $local 'D3DSCache'); risk = 'safe' }
        @{ id = 'steam_html'; name = 'Steam HTML cache'; path = (Join-Path $local 'Steam\htmlcache'); risk = 'safe' }
        @{ id = 'epic_cache'; name = 'Epic cache'; path = (Join-Path $local 'EpicGamesLauncher\Saved\webcache'); risk = 'safe' }
        @{ id = 'battle_cache'; name = 'Battle.net cache'; path = (Join-Path $local 'Battle.net\Cache'); risk = 'safe' }
        @{ id = 'discord_cache'; name = 'Discord cache'; path = (Join-Path $roaming 'discord\Cache'); risk = 'safe' }
        @{ id = 'temp_user'; name = 'User temp files'; path = (Join-Path $local 'Temp'); risk = 'safe' }
    )
    $steamShader = @(Get-OptiSteamShaderPaths)
    if ($steamShader.Count -gt 0) {
        $targets += @{ id = 'steam_shader'; name = 'Steam shader cache'; path = ($steamShader -join ' ; '); paths = $steamShader; risk = 'safe' }
    }
    foreach ($line in @(Get-OptiListLines -RelativeName 'game-cache-paths.txt')) {
        $expanded = [Environment]::ExpandEnvironmentVariables($line)
        if ($expanded) {
            $targets += @{ id = ("extra_{0}" -f ($targets.Count)); name = $expanded; path = $expanded; risk = 'safe' }
        }
    }
    foreach ($t in $targets) {
        if (-not $t.ContainsKey('paths')) { $t.paths = @($t.path) }
    }
    return $targets
}

function Invoke-OptiCleanupScan {
    Write-OptiProgress -Percent 5 -Phase 'Cleanup' -Detail 'Scan...'
    $targets = @(Get-OptiCleanupTargets)
    $results = @()
    $total = [long]0
    $i = 0
    foreach ($t in $targets) {
        $i++
        Write-OptiProgress -Percent (5 + [int](90 * $i / [math]::Max(1, $targets.Count))) -Phase 'Cleanup' -Detail $t.name
        $present = @($t.paths | Where-Object { Test-Path -LiteralPath $_ })
        $exists = $present.Count -gt 0
        $bytes = [long]0
        foreach ($path in $present) { $bytes += Get-OptiPathSizeBytes -Path $path }
        $total += $bytes
        $results += @{
            id      = $t.id
            name    = $t.name
            path    = $t.path
            exists  = $exists
            bytes   = $bytes
            size    = (Format-OptiSize $bytes)
            risk    = $t.risk
        }
    }
    return @{
        items = $results
        totalBytes = $total
        totalSize = (Format-OptiSize $total)
    }
}

function Remove-OptiTreeNoFollow {
    <#
      Delete the contents of a cache folder without following junctions or links:
      a link is removed itself, never what it points to.
    #>
    param([string]$Path)
    foreach ($child in @(Get-ChildItem -LiteralPath $Path -Force -ErrorAction SilentlyContinue)) {
        try {
            $isLink = [bool]($child.Attributes -band [IO.FileAttributes]::ReparsePoint)
            if ($child.PSIsContainer) {
                if ($isLink) {
                    [IO.Directory]::Delete($child.FullName, $false)
                } else {
                    Remove-OptiTreeNoFollow -Path $child.FullName
                    [IO.Directory]::Delete($child.FullName, $false)
                }
            } else {
                $child.Attributes = [IO.FileAttributes]::Normal
                [IO.File]::Delete($child.FullName)
            }
        } catch { }
    }
}

function Invoke-OptiCleanupRun {
    param(
        [string[]]$Ids,
        [string]$LogPath
    )
    Write-OptiProgress -Percent 5 -Phase 'Cleanup' -Detail 'Nettoyage...'
    $targets = @(Get-OptiCleanupTargets)
    if ($Ids -and $Ids.Count -gt 0) {
        $targets = @($targets | Where-Object { $Ids -contains $_.id })
    }
    $freed = [long]0
    $cleaned = @()
    $errors = @()
    $i = 0
    foreach ($t in $targets) {
        $i++
        Write-OptiProgress -Percent (5 + [int](90 * $i / [math]::Max(1, $targets.Count))) -Phase 'Cleanup' -Detail $t.name
        $allowed = @()
        foreach ($path in @($t.paths | Where-Object { Test-Path -LiteralPath $_ })) {
            try {
                if ($t.id -eq 'steam_shader') {
                    Assert-OptiSteamShaderPath -Path $path
                } else {
                    Assert-OptiSafeUserPath -Path $path
                }
                $allowed += $path
            } catch {
                $errors += @{ id = $t.id; error = $_.Exception.Message }
            }
        }
        if ($allowed.Count -eq 0) { continue }
        try {
            $delta = [long]0
            foreach ($path in $allowed) {
                $before = Get-OptiPathSizeBytes -Path $path
                if ((Get-Item -LiteralPath $path -Force).PSIsContainer) {
                    Remove-OptiTreeNoFollow -Path $path
                } else {
                    Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
                }
                $delta += [math]::Max([long]0, $before - (Get-OptiPathSizeBytes -Path $path))
            }
            $freed += $delta
            $cleaned += @{ id = $t.id; name = $t.name; freed = $delta; freedLabel = (Format-OptiSize $delta) }
            Write-OptiLog -Message ("Cleaned {0}: {1}" -f $t.name, (Format-OptiSize $delta)) -LogPath $LogPath -Level OK
        } catch {
            $errors += @{ id = $t.id; error = $_.Exception.Message }
            Write-OptiLog -Message ("Cleanup fail {0}: {1}" -f $t.name, $_.Exception.Message) -LogPath $LogPath -Level ERROR
        }
    }
    return @{
        Success = $true
        Message = ("Libéré {0}" -f (Format-OptiSize $freed))
        freedBytes = $freed
        freedSize = (Format-OptiSize $freed)
        cleaned = $cleaned
        errors = $errors
    }
}
