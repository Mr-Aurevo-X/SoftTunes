# Copyright (C) 2026 Mr-Aurevo-X
# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Mr-Aurevo-X | https://github.com/Mr-Aurevo-X

#Requires -Version 5.1
# Network.ps1 — DNS presets and DNS flush

function Get-OptiDnsPresets {
    $presets = @(
        @{ id = 'cloudflare'; name = 'Cloudflare'; servers = @('1.1.1.1', '1.0.0.1') }
        @{ id = 'google'; name = 'Google'; servers = @('8.8.8.8', '8.8.4.4') }
        @{ id = 'quad9'; name = 'Quad9'; servers = @('9.9.9.9', '149.112.112.112') }
        @{ id = 'dhcp'; name = 'Automatique (DHCP)'; servers = @() }
    )
    foreach ($line in @(Get-OptiListLines -RelativeName 'dns-presets.txt')) {
        # format: id|name|ip1,ip2
        $parts = $line -split '\|'
        if ($parts.Count -ge 3) {
            $presets += @{
                id = $parts[0].Trim()
                name = $parts[1].Trim()
                servers = @($parts[2].Split(',') | ForEach-Object { $_.Trim() } | Where-Object { $_ })
            }
        }
    }
    return $presets
}

function Invoke-OptiDnsFlush {
    param([string]$LogPath)
    Write-OptiProgress -Percent 30 -Phase 'Réseau' -Detail 'ipconfig /flushdns...'
    $out = ipconfig /flushdns 2>&1 | Out-String
    try { Clear-DnsClientCache -ErrorAction SilentlyContinue } catch { }
    Write-OptiLog -Message "DNS flush: $out" -LogPath $LogPath -Level OK
    return @{ Success = $true; Message = 'Cache DNS vidé'; detail = $out.Trim() }
}

function Get-OptiDnsStatic {
    <# Servers set by hand on one interface (NameServer). Empty = automatic, whatever the box hands out. #>
    param([string]$Guid, [string]$Stack)
    $st = Get-OptiRegState -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$Stack\Parameters\Interfaces\$Guid" -Name 'NameServer'
    if (-not $st.exists) { return @() }
    return @(([string]$st.value) -split '[\s,;]+' | Where-Object { $_ })
}

function Restore-OptiDnsState {
    <# Puts back the servers each adapter had (none = automatic). Returns what is not as before. #>
    param([object[]]$Adapters)
    foreach ($a in $Adapters) {
        $label = "DNS ($($a.alias))"
        $guid = [string]$a.guid
        $want4 = @($a.ipv4 | Where-Object { $_ })
        $want6 = @($a.ipv6 | Where-Object { $_ })
        $ip = $null
        if ($guid -notmatch '^\{[0-9a-fA-F-]{36}\}$' -or
            @(@($want4) + @($want6) | Where-Object { -not [Net.IPAddress]::TryParse([string]$_, [ref]$ip) }).Count) { $label; continue }
        try {
            $same = { (@(Get-OptiDnsStatic -Guid $guid -Stack 'Tcpip') -join ',') -eq ($want4 -join ',') -and
                      (@(Get-OptiDnsStatic -Guid $guid -Stack 'Tcpip6') -join ',') -eq ($want6 -join ',') }
            if (& $same) { continue }   # not changed: the adapter is left alone
            $nic = @(Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { [string]$_.InterfaceGuid -eq $guid }) | Select-Object -First 1
            if (-not $nic) { $label; continue }
            Set-DnsClientServerAddress -InterfaceIndex $nic.ifIndex -ResetServerAddresses -ErrorAction Stop
            if ($want4.Count) { Set-DnsClientServerAddress -InterfaceIndex $nic.ifIndex -ServerAddresses $want4 -ErrorAction Stop }
            if ($want6.Count) { Set-DnsClientServerAddress -InterfaceIndex $nic.ifIndex -ServerAddresses $want6 -ErrorAction Stop }
            if (-not (& $same)) { $label }
        } catch { $label }
    }
}

function Set-OptiDnsPreset {
    param(
        [string]$PresetId = 'cloudflare',
        [string]$LogPath
    )
    Write-OptiProgress -Percent 20 -Phase 'Réseau' -Detail 'DNS...'
    $presets = @(Get-OptiDnsPresets)
    $preset = $presets | Where-Object { $_.id -eq $PresetId } | Select-Object -First 1
    if (-not $preset) { return @{ Success = $false; Message = "Preset inconnu: $PresetId" } }

    $targets = @(Get-NetAdapter -ErrorAction SilentlyContinue |
        Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -notmatch 'Virtual|Hyper-V|VPN' })
    $before = @($targets | ForEach-Object {
        $guid = [string]$_.InterfaceGuid
        @{ guid = $guid; alias = [string]$_.Name
           ipv4 = @(Get-OptiDnsStatic -Guid $guid -Stack 'Tcpip'); ipv6 = @(Get-OptiDnsStatic -Guid $guid -Stack 'Tcpip6') }
    })
    if ($targets.Count) { $null = New-OptiUndoSnapshot -Name 'network-dns' -Data @{ adapters = $before; preset = $PresetId } }

    $applied = @()
    $targets | ForEach-Object {
        try {
            if ($PresetId -eq 'dhcp' -or -not $preset.servers -or $preset.servers.Count -eq 0) {
                Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ResetServerAddresses -ErrorAction Stop
            } else {
                Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ServerAddresses $preset.servers -ErrorAction Stop
            }
            $applied += $_.Name
        } catch {
            Write-OptiLog -Message ("DNS fail {0}: {1}" -f $_.Name, $_.Exception.Message) -LogPath $LogPath -Level WARN
        }
    }
    Write-OptiLog -Message ("DNS preset {0} on: {1}" -f $PresetId, ($applied -join ', ')) -LogPath $LogPath -Level OK
    return @{ Success = $true; Message = "DNS: $($preset.name)"; adapters = $applied; preset = $preset }
}
