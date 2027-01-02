# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Visual.ps1 — reduce Windows visual effects for gaming

function Get-OptiVisualSettings {
    $visualFx = 0
    $animations = '1'
    $transparency = 1
    try {
        $v = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -ErrorAction SilentlyContinue
        if ($null -ne $v.VisualFXSetting) { $visualFx = [int]$v.VisualFXSetting }
    } catch { }
    try {
        $a = Get-ItemProperty -Path 'HKCU:\Control Panel\Desktop\WindowMetrics' -ErrorAction SilentlyContinue
        if ($null -ne $a.MinAnimate) { $animations = [string]$a.MinAnimate }
    } catch { }
    try {
        $t = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -ErrorAction SilentlyContinue
        if ($null -ne $t.EnableTransparency) { $transparency = [int]$t.EnableTransparency }
    } catch { }
    return @{ visualFx = $visualFx; animations = $animations; transparency = $transparency }
}

function Set-OptiVisualGaming {
    param(
        [bool]$ReduceEffects = $true,
        [bool]$DisableAnimations = $true,
        [bool]$DisableTransparency = $true,
        [string]$LogPath
    )
    $prev = Get-OptiVisualSettings
    $wanted = @{ effects = $ReduceEffects; animations = $DisableAnimations; transparency = $DisableTransparency }
    $specs = @($script:OptiRegSpecs.visual | Where-Object { $wanted[$_.group] })
    $null = New-OptiUndoSnapshot -Name 'visual' -Data @{ values = (Get-OptiRegSnapshot -Specs $specs) }
    foreach ($s in $specs) { $null = Set-OptiRegValue -Path $s.path -Name $s.name -Value $s.gaming -Kind $s.kind }

    Write-OptiLog -Message 'Visual gaming applied' -LogPath $LogPath -Level OK
    return @{
        Success = $true
        Message = 'Effets visuels réduits (undo disponible)'
        settings = (Get-OptiVisualSettings)
        previous = $prev
    }
}
