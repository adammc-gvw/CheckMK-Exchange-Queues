# exchange_queues.ps1 - CheckMK Windows agent plugin
# Reports Exchange transport queues via Get-Queue (Mailbox and Edge Transport).
# Deploy to: C:\ProgramData\checkmk\agent\plugins\
# Run it async (cache_age ~120s): loading the Exchange snap-in takes 5-20s.

$ErrorActionPreference = 'Stop'
$WarningPreference     = 'SilentlyContinue'
$ProgressPreference    = 'SilentlyContinue'

function Clean([object]$Value) {
    if ($null -eq $Value) { return '' }
    return (([string]$Value) -replace '[\|\r\n\t]', ' ').Trim()
}

Write-Output '<<<exchange_queues:sep(124)>>>'

try {
    # 2013/2016/2019/SE use ...SnapIn; E2010 is a fallback for older/Edge builds.
    $candidates = @('Microsoft.Exchange.Management.PowerShell.SnapIn',
                    'Microsoft.Exchange.Management.PowerShell.E2010')
    $loaded = $false
    foreach ($name in $candidates) {
        if (Get-PSSnapin -Name $name -ErrorAction SilentlyContinue) { $loaded = $true; break }
        if (Get-PSSnapin -Registered -Name $name -ErrorAction SilentlyContinue) {
            Add-PSSnapin -Name $name -ErrorAction Stop
            $loaded = $true
            break
        }
    }
    if (-not $loaded) { throw 'No Exchange management snap-in is registered on this host' }

    $queues = @(Get-Queue -ResultSize Unlimited -ErrorAction Stop)

    Write-Output ('STATUS|OK|{0}' -f $env:COMPUTERNAME)
    foreach ($q in $queues) {
        Write-Output ('QUEUE|{0}|{1}|{2}|{3}|{4}|{5}' -f `
            (Clean $q.Identity), (Clean $q.DeliveryType), (Clean $q.Status),
            [int]$q.MessageCount, (Clean $q.NextHopDomain), (Clean $q.LastError))
    }
}
catch {
    Write-Output ('STATUS|ERROR|{0}' -f (Clean $_.Exception.Message))
}
