# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# GameMode.ps1 — Game Mode, Game Bar/DVR, Focus Assist

function Get-OptiGameModeSettings {
    $gameMode = $true
    $gameBar = $true
    $dvr = $true
    try {
        $gm = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\GameBar' -ErrorAction SilentlyContinue
        if ($null -ne $gm.AutoGameModeEnabled) { $gameMode = [int]$gm.AutoGameModeEnabled -eq 1 }
    } catch { }
    try {
        $dvrKey = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR' -ErrorAction SilentlyContinue
        if ($null -ne $dvrKey.AppCaptureEnabled) { $gameBar = [int]$dvrKey.AppCaptureEnabled -eq 1; $dvr = $gameBar }
    } catch { }
    $focus = 0
    try {
        $fa = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\CloudStore' -ErrorAction SilentlyContinue
        # Focus Assist via Settings registry (Windows 10/11)
        $qi = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\QuietHours' -ErrorAction SilentlyContinue
        if ($null -ne $qi.Enabled) { $focus = [int]$qi.Enabled }
    } catch { }
    return @{
        gameMode = $gameMode
        gameBar  = $gameBar
        gameDvr  = $dvr
        focusAssist = $focus
    }
}

function Set-OptiGameModeSettings {
    param(
        [bool]$GameMode = $true,
        [bool]$DisableGameBar = $true,
        [bool]$FocusAssist = $true,
        [string]$LogPath
    )
    $specs = @($script:OptiRegSpecs.gamemode | Where-Object { $FocusAssist -or $_.id -ne 'FocusAssist' })
    $null = New-OptiUndoSnapshot -Name 'gamemode' -Data @{ values = (Get-OptiRegSnapshot -Specs $specs) }

    $bar = if ($DisableGameBar) { 0 } else { 1 }
    $target = @{
        AutoGameModeEnabled = [int]$GameMode
        AllowAutoGameMode   = [int]$GameMode
        AppCaptureEnabled   = $bar
        GameDVR_Enabled     = $bar
        FocusAssist         = 1
    }
    foreach ($s in $specs) { $null = Set-OptiRegValue -Path $s.path -Name $s.name -Value $target[$s.id] -Kind 'DWord' }

    Write-OptiLog -Message "GameMode=$GameMode DisableGameBar=$DisableGameBar Focus=$FocusAssist" -LogPath $LogPath -Level OK
    return @{
        Success = $true
        Message = 'Paramètres Game Mode appliqués'
        settings = (Get-OptiGameModeSettings)
    }
}
