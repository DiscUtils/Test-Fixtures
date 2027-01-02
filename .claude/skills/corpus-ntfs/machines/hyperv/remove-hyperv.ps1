#Requires -RunAsAdministrator
<#
Takes back what setup-hyperv.ps1 made: the machine with its disks, the switch, the SSH key pair, and the group membership
if that script added it. It asks first. The Windows ISO stays.

    powershell -ExecutionPolicy RemoteSigned -File remove-hyperv.ps1
#>
param(
    [string]$Folder,                           # default: machines\server2025 of the fixtures folder
    [string]$Name   = 'corpus-server2025',
    [string]$Switch = 'corpus-internal'
)
$ErrorActionPreference = 'Stop'
$fixtures = if ($env:CORPUS_FIXTURES) { $env:CORPUS_FIXTURES } else { [IO.Path]::GetFullPath("$PSScriptRoot\..\..\..\..\..\..\..") }
if (-not $Folder) { $Folder = Join-Path $fixtures 'machines\server2025' }
$state = Join-Path $Folder 'setup-state.json'
$key   = Join-Path $env:USERPROFILE '.ssh\corpus-server2025'
$did   = if (Test-Path $state) { Get-Content $state -Raw | ConvertFrom-Json }
$vm    = if ($did.MadeMachine) { Get-VM -Name $Name -ErrorAction SilentlyContinue }     # only a machine that the setup script made
$files = @('system.vhdx', 'log.vhdx', 'answer.iso', 'answer', 'known_hosts', 'ready.txt') | ForEach-Object { Join-Path $Folder $_ } | Where-Object { Test-Path $_ }

Write-Host 'This will be deleted for good:'
if ($vm) { Write-Host "  the machine $Name, with its checkpoints" }
$files | ForEach-Object { Write-Host "  $_" }
if ($did.MadeSwitch) { Write-Host "  the switch $Switch" }
if ($did.MadeKey) { Write-Host "  $key and $key.pub" }
if ($did.AddedToGroup) { Write-Host '  your membership in "Hyper-V Administrators"' }
if ((Read-Host 'Type yes to go on') -ne 'yes') { Write-Host 'Nothing was done.'; exit 1 }

if ($vm) {
    if ($vm.State -ne 'Off') { Stop-VM -Name $Name -TurnOff -Force }
    Get-VMSnapshot -VMName $Name -ErrorAction SilentlyContinue | Remove-VMSnapshot
    while ((Get-VM -Name $Name).Status -like '*erg*') { Start-Sleep 2 }     # the disks of checkpoints are being merged
    Remove-VM -Name $Name -Force
}
$files | ForEach-Object { Remove-Item $_ -Recurse }
if ($did.MadeSwitch -and (Get-VMSwitch -Name $Switch -ErrorAction SilentlyContinue)) { Remove-VMSwitch -Name $Switch -Force }
if ($did.MadeKey) { Remove-Item $key, "$key.pub" -ErrorAction SilentlyContinue }
if ($did.AddedToGroup) { Remove-LocalGroupMember -SID 'S-1-5-32-578' -Member $did.User }
if (Test-Path $state) { Remove-Item $state }
Write-Host "Done. What is left in $Folder was not made by the script."
