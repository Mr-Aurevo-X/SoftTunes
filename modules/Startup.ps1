# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Startup.ps1 — list / disable user startup entries (safe)

function Get-OptiStartupItems {
    $items = @()
    $runKeys = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
    )
    $safe = @(Get-OptiListLines -RelativeName 'startup-safe.txt')
    foreach ($key in $runKeys) {
        if (-not (Test-Path -LiteralPath $key)) { continue }
        $props = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if (-not $props) { continue }
        $props.PSObject.Properties | Where-Object {
            $_.Name -notmatch '^PS' -and $_.Name -ne '(default)'
        } | ForEach-Object {
            $name = $_.Name
            $cmd = [string]$_.Value
            $protected = $false
            foreach ($s in $safe) {
                if ($name -like "*$s*" -or $cmd -like "*$s*") { $protected = $true; break }
            }
            $items += @{
                Name = $name
                Command = $cmd
                Hive = $key
                Protected = $protected
                Enabled = $true
            }
        }
    }
    $startupDir = [Environment]::GetFolderPath('Startup')
    if ($startupDir -and (Test-Path -LiteralPath $startupDir)) {
        Get-ChildItem -LiteralPath $startupDir -File -ErrorAction SilentlyContinue |
            Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } | ForEach-Object {
            $items += @{
                Name = $_.BaseName
                Command = $_.FullName
                Hive = 'StartupFolder'
                Protected = $false
                Enabled = $true
            }
        }
    }
    return $items
}

function Get-OptiRunKeyHandle {
    param([string]$Hive, [bool]$Writable)
    $root = switch ($Hive) {
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' { [Microsoft.Win32.Registry]::CurrentUser }
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run' { [Microsoft.Win32.Registry]::LocalMachine }
        default { throw "Hive refused: $Hive" }
    }
    $key = $root.CreateSubKey('Software\Microsoft\Windows\CurrentVersion\Run', $Writable)
    if (-not $key) { throw "Run key unavailable: $Hive" }
    return $key
}

function Set-OptiRunValue {
    param([string]$Hive, [string]$Name, [string]$Command)
    $key = Get-OptiRunKeyHandle -Hive $Hive -Writable $true
    try { $key.SetValue($Name, $Command, [Microsoft.Win32.RegistryValueKind]::String) } finally { $key.Close() }
}

function Remove-OptiRunValue {
    param([string]$Hive, [string]$Name)
    $key = Get-OptiRunKeyHandle -Hive $Hive -Writable $true
    try { $key.DeleteValue($Name, $true) } finally { $key.Close() }
}

function Disable-OptiStartupItems {
    <#
      The page only names the entries. Hive, command, file path and protection are
      read again here, so a request cannot point at another key, value or file.
    #>
    param(
        [object[]]$Items,
        [string]$LogPath
    )
    $current = @(Get-OptiStartupItems)
    $disabled = @()
    $skipped = @()
    foreach ($req in @($Items)) {
        $name = [string]$req.Name
        $hive = [string]$req.Hive
        $it = $current | Where-Object { $_.Name -ceq $name -and $_.Hive -eq $hive } | Select-Object -First 1
        if (-not $it) {
            $skipped += @{ Name = $name; Reason = 'not found' }
            continue
        }
        if ($it.Protected) {
            $skipped += @{ Name = $name; Reason = 'protected' }
            continue
        }
        try {
            if ($it.Hive -eq 'StartupFolder') {
                $path = [string]$it.Command
                $bak = Join-Path (Get-OptiDataDir) 'startup-disabled'
                Assert-OptiSafeUserPath -Path $path
                Assert-OptiSafeUserPath -Path $bak
                if (-not (Test-Path -LiteralPath $bak)) { New-Item -ItemType Directory -Path $bak -Force | Out-Null }
                $destPath = Join-Path $bak ([IO.Path]::GetFileName($path))
                $null = New-OptiUndoSnapshot -Name ("startup-folder-$name") -Data @{
                    folderFile = $destPath
                    folderDest = $path
                    name       = $name
                }
                Move-Item -LiteralPath $path -Destination $destPath -Force -ErrorAction Stop
                $disabled += $name
            } else {
                # The value as stored: type and variables not expanded.
                $values = Get-OptiRegSnapshot -Specs @(@{ id = 'run'; path = $it.Hive; name = $it.Name })
                $null = New-OptiUndoSnapshot -Name ("startup-$name") -Data @{ hive = $it.Hive; name = $it.Name; command = $it.Command; values = $values }
                Remove-OptiRunValue -Hive $it.Hive -Name $it.Name
                $disabled += $name
                Write-OptiLog -Message "Startup disabled: $name" -LogPath $LogPath -Level OK
            }
        } catch {
            $skipped += @{ Name = $name; Reason = $_.Exception.Message }
        }
    }
    return @{ Success = $true; Message = ("{0} démarrages désactivés" -f $disabled.Count); disabled = $disabled; skipped = $skipped }
}
