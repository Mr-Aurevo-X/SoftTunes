# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Services.ps1 — gaming-safe service toggles with protect list

function Get-OptiProtectServices {
    $list = @(Get-OptiListLines -RelativeName 'protect-services.txt')
    if ($list.Count -eq 0) {
        return @(
            'WinDefend', 'WdNisSvc', 'Sense', 'mpssvc', 'wuauserv', 'UsoSvc', 'WaaSMedicSvc',
            'AudioEndpointBuilder', 'Audiosrv', 'RpcSs', 'DcomLaunch', 'Dhcp', 'Dnscache',
            'NlaSvc', 'netprofm', 'nsi', 'EventLog', 'Power', 'Schedule', 'ProfSvc',
            'SamSs', 'LanmanServer', 'LanmanWorkstation', 'CryptSvc', 'BFE', 'CoreMessagingRegistrar'
        )
    }
    return $list
}

function Get-OptiGamingServices {
    $names = @(Get-OptiListLines -RelativeName 'gaming-services.txt')
    if ($names.Count -eq 0) {
        $names = @(
            'SysMain', 'WSearch', 'DiagTrack', 'dmwappushservice', 'MapsBroker',
            'Fax', 'XblAuthManager', 'XblGameSave', 'XboxNetApiSvc', 'XboxGipSvc',
            'WMPNetworkSvc', 'RemoteRegistry', 'RetailDemo', 'PhoneSvc'
        )
    }
    $protect = @(Get-OptiProtectServices)
    $items = @()
    foreach ($n in $names) {
        if ($protect -contains $n) { continue }
        try {
            $svc = Get-Service -Name $n -ErrorAction Stop
            $items += @{
                Name = $svc.Name
                DisplayName = $svc.DisplayName
                Status = [string]$svc.Status
                StartType = [string]$svc.StartType
                Protected = $false
            }
        } catch {
            $items += @{
                Name = $n
                DisplayName = $n
                Status = 'Missing'
                StartType = 'Unknown'
                Protected = $false
            }
        }
    }
    return $items
}

function Get-OptiServiceSpec {
    # Delayed start is not in Get-Service: read and put back as it is in the service key.
    param([string]$Name)
    return @{ id = 'DelayedAutostart'; path = "HKLM:\SYSTEM\CurrentControlSet\Services\$Name"; name = 'DelayedAutostart' }
}

function Restore-OptiService {
    <# Start type, delayed start, state and the dependents that were running; then read again. #>
    param($Saved)
    $name = [string]$Saved.Name
    $type = [string]$Saved.StartType
    $status = [string]$Saved.Status
    try {
        # A disabled service cannot be started: open it first when it was running.
        $first = if ($type -eq 'Disabled' -and $status -eq 'Running') { 'Manual' } else { $type }
        Set-Service -Name $name -StartupType $first -ErrorAction Stop
        $now = Get-Service -Name $name -ErrorAction Stop
        if ($status -eq 'Running' -and [string]$now.Status -ne 'Running') { Start-Service -Name $name -ErrorAction Stop }
        if ($status -eq 'Stopped' -and [string]$now.Status -ne 'Stopped') { Stop-Service -Name $name -Force -ErrorAction Stop }
        if ($first -ne $type) { Set-Service -Name $name -StartupType $type -ErrorAction Stop }
        $late = @()
        if ($Saved.values) { $late = @(Restore-OptiRegSnapshot -Specs @(Get-OptiServiceSpec -Name $name) -Values $Saved.values) }

        # Only services that really depend on this one are started.
        $dependents = @((Get-Service -Name $name -ErrorAction Stop).DependentServices | ForEach-Object { [string]$_.Name })
        $wanted = @($Saved.Dependents | Where-Object { $dependents -contains $_ })
        foreach ($d in $wanted) {
            if ([string](Get-Service -Name $d -ErrorAction Stop).Status -ne 'Running') { Start-Service -Name $d -ErrorAction Stop }
        }

        $now = Get-Service -Name $name -ErrorAction Stop
        if ($late.Count -or [string]$now.StartType -ne $type) { return $false }
        if (@('Running', 'Stopped') -contains $status -and [string]$now.Status -ne $status) { return $false }
        foreach ($d in $wanted) { if ([string](Get-Service -Name $d).Status -ne 'Running') { return $false } }
        return $true
    } catch { return $false }
}

function Set-OptiGamingServices {
    param(
        [string[]]$DisableNames,
        [string]$LogPath
    )
    $protect = @(Get-OptiProtectServices)
    $allowed = @(Get-OptiGamingServices | ForEach-Object { [string]$_.Name })
    $snapshot = @()
    $changed = @()
    $skipped = @()
    foreach ($n in @($DisableNames | ForEach-Object { [string]$_ })) {
        if ($protect -contains $n) {
            $skipped += @{ Name = $n; Reason = 'protected' }
            continue
        }
        if ($n -notmatch '^[A-Za-z0-9_.\-]{1,80}$' -or $allowed -notcontains $n) {
            $skipped += @{ Name = $n; Reason = 'not in the gaming services list' }
            continue
        }
        try {
            $svc = Get-Service -Name $n -ErrorAction Stop
            $snapshot += @{
                Name       = $svc.Name
                Status     = [string]$svc.Status
                StartType  = [string]$svc.StartType
                Dependents = @($svc.DependentServices | Where-Object { [string]$_.Status -eq 'Running' } | ForEach-Object { [string]$_.Name })
                values     = Get-OptiRegSnapshot -Specs @(Get-OptiServiceSpec -Name $svc.Name)
            }
        } catch {
            $skipped += @{ Name = $n; Reason = $_.Exception.Message }
        }
    }
    # Saved before the first change.
    if ($snapshot.Count -gt 0) {
        $null = New-OptiUndoSnapshot -Name 'services' -Data @{ services = $snapshot }
    }
    foreach ($s in $snapshot) {
        $n = $s.Name
        try {
            Stop-Service -Name $n -Force -ErrorAction SilentlyContinue
            Set-Service -Name $n -StartupType Manual -ErrorAction SilentlyContinue
            $changed += $n
            Write-OptiLog -Message "Service $n -> Manual/Stopped" -LogPath $LogPath -Level OK
        } catch {
            $skipped += @{ Name = $n; Reason = $_.Exception.Message }
        }
    }
    return @{
        Success = $true
        Message = ("{0} services ajustés" -f $changed.Count)
        changed = $changed
        skipped = $skipped
    }
}
