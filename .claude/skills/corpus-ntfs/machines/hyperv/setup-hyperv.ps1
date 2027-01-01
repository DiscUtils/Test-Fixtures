#Requires -RunAsAdministrator
<#
Makes the Windows Server 2025 machine of the NTFS corpus on this PC. Read it, then run it once as administrator:

    powershell -ExecutionPolicy RemoteSigned -File setup-hyperv.ps1

It first prints what it will do and waits for "yes". A second run does only what is missing.
remove-hyperv.ps1 takes everything back.
#>
param(
    [string]$Iso,                              # default: media\windows of the fixtures folder
    [string]$Folder,                           # default: machines\server2025 of the fixtures folder
    [string]$Name   = 'corpus-server2025',
    [string]$Switch = 'corpus-internal',
    [string]$HostIp = '192.168.213.1'          # the machine gets .2 (prepare-machine.ps1 has the same numbers)
)
$ErrorActionPreference = 'Stop'
$here  = Split-Path -Parent $MyInvocation.MyCommand.Path
# the fixtures folder is two above the repository unless CORPUS_FIXTURES names it
$fixtures = if ($env:CORPUS_FIXTURES) { $env:CORPUS_FIXTURES } else { [IO.Path]::GetFullPath("$here\..\..\..\..\..\..\..") }
if (-not $Folder) { $Folder = Join-Path $fixtures 'machines\server2025' }
if (-not $Iso) { $Iso = Get-ChildItem (Join-Path $fixtures 'media\windows\26100*SERVER_EVAL*.iso') | Select-Object -First 1 -ExpandProperty FullName }
$me    = [Security.Principal.WindowsIdentity]::GetCurrent()
$key   = Join-Path $env:USERPROFILE '.ssh\corpus-server2025'
$answer = Join-Path $Folder 'answer.iso'       # holds the password you choose; deleted at the end
$state = Join-Path $Folder 'setup-state.json'  # what this script added, for remove-hyperv.ps1
$guest = $HostIp -replace '\d+$', '2'
if (-not $Iso -or -not (Test-Path $Iso)) { throw 'The Server 2025 ISO was not found. Give it with -Iso.' }

Write-Host @"
This script will, where it is not done already:
  1. add $($me.Name) to the local group "Hyper-V Administrators"
     (that account can then control every virtual machine on this PC without an administrator prompt)
  2. make the internal switch "$Switch" and give this PC the address $HostIp on it
     (only this PC and the machine are on it: no internet, no other network)
  3. make a key pair without a passphrase for SSH: $key
  4. ask you for a password for the machine's Administrator, and put it with the answer file on $answer
  5. make the machine "$Name" in $Folder : 4 processors, 4 GB, a 40 GB disk that grows
     and start it; Windows installs itself from
     $Iso
     The answer file accepts Microsoft's licence terms of the evaluation in your name.
     Inside the machine only, updates and tasks that write to disks are turned off (prepare-machine.ps1).
  6. wait until it answers (about half an hour), then delete $answer,
     take the discs out and add a 1 GB disk for logs
Nothing else on this PC is changed.
"@
if ((Read-Host 'Type yes to go on') -ne 'yes') { Write-Host 'Nothing was done.'; exit 1 }

New-Item -ItemType Directory -Force $Folder | Out-Null
$did = @{ User = $me.User.Value; AddedToGroup = $false; MadeSwitch = $false; MadeKey = $false; MadeMachine = $false; Started = $false }
if (Test-Path $state) { $old = Get-Content $state -Raw | ConvertFrom-Json; foreach ($k in @($did.Keys)) { $did[$k] = $old.$k } }
function Save-State { $did | ConvertTo-Json | Set-Content $state }

Write-Host '1. group'
try { Add-LocalGroupMember -SID 'S-1-5-32-578' -Member $me.User.Value; $did.AddedToGroup = $true; Save-State }
catch { if ($_.FullyQualifiedErrorId -notlike 'MemberExists*') { throw }; Write-Host '   already a member' }

Write-Host '2. switch'
if (-not (Get-VMSwitch -Name $Switch -ErrorAction SilentlyContinue)) { New-VMSwitch -Name $Switch -SwitchType Internal | Out-Null; $did.MadeSwitch = $true; Save-State }
if (-not (Get-NetIPAddress -IPAddress $HostIp -ErrorAction SilentlyContinue)) { New-NetIPAddress -InterfaceAlias "vEthernet ($Switch)" -IPAddress $HostIp -PrefixLength 24 | Out-Null }

Write-Host '3. key'
if (-not (Test-Path $key)) {
    New-Item -ItemType Directory -Force (Split-Path $key) | Out-Null
    Start-Process ssh-keygen.exe -ArgumentList "-q -t ed25519 -C corpus-server2025 -N `"`" -f `"$key`"" -NoNewWindow -Wait
    if (-not (Test-Path "$key.pub")) { throw 'ssh-keygen made no key.' }
    $did.MadeKey = $true; Save-State
}

$ready = Join-Path $Folder 'ready.txt'
if (Test-Path $ready) { Write-Host 'The machine is finished already.'; exit 0 }

$there = Get-VM -Name $Name -ErrorAction SilentlyContinue
if ($there -and -not $did.MadeMachine) { throw "There is a machine named $Name that this script did not make. Nothing was done to it." }
if ($there -and -not $did.Started) {
    Write-Host '   the last run stopped before Windows'' setup began: its empty machine is made again'
    if ($there.State -ne 'Off') { Stop-VM -Name $Name -TurnOff -Force }
    Remove-VM -Name $Name -Force; if (Test-Path "$Folder\system.vhdx") { Remove-Item "$Folder\system.vhdx" }
    $there = $null
}
$new = -not $there
if ($new) {
    Write-Host '4. password for Administrator of the machine: 8 characters or more, with upper case, lower case and digits'
    do {
        $a = [Net.NetworkCredential]::new('', (Read-Host '   password' -AsSecureString)).Password
        $b = [Net.NetworkCredential]::new('', (Read-Host '   again' -AsSecureString)).Password
        $good = $a -ceq $b -and $a.Length -ge 8 -and $a -cmatch '[A-Z]' -and $a -cmatch '[a-z]' -and $a -match '\d'
        if (-not $good) { Write-Host '   they differ, or it is too simple' }
    } until ($good)
    $work = Join-Path $Folder 'answer'; New-Item -ItemType Directory -Force $work | Out-Null
    try {
    (Get-Content "$here\autounattend.xml" -Raw).Replace('@PASSWORD@', [Security.SecurityElement]::Escape($a)) | Set-Content "$work\autounattend.xml" -Encoding UTF8
    Copy-Item "$here\prepare-machine.ps1" $work; Copy-Item "$key.pub" "$work\key.pub"
    & "$here\make-iso.ps1" -Source $work -Target $answer -Label CORPUS
    } finally { Remove-Item $work -Recurse -Force; $a = $b = $null }       # the password stays only on answer.iso

    Write-Host '5. machine'
    New-VM -Name $Name -Generation 2 -MemoryStartupBytes 4GB -Path $Folder -NewVHDPath "$Folder\system.vhdx" -NewVHDSizeBytes 40GB -SwitchName $Switch | Out-Null
    $did.MadeMachine = $true; $did.Started = $false; Save-State
    Set-VM -Name $Name -ProcessorCount 4 -StaticMemory -AutomaticCheckpointsEnabled $false -CheckpointType Standard -AutomaticStartAction Nothing -AutomaticStopAction ShutDown
    Add-VMDvdDrive -VMName $Name -Path $Iso
    Add-VMDvdDrive -VMName $Name -Path $answer
    Set-VMFirmware -VMName $Name -FirstBootDevice (Get-VMDvdDrive -VMName $Name | Where-Object Path -eq $Iso)
}
if ((Get-VM -Name $Name).State -ne 'Running') {
    Start-VM -Name $Name
    if ($new) {      # never again later: it would start the installation anew
        # the disc asks for a key press; the machine's own keyboard gives it, for the first 15 seconds only
        $vm = Get-CimInstance -Namespace root\virtualization\v2 -ClassName Msvm_ComputerSystem -Filter "Name='$((Get-VM -Name $Name).Id)'"
        $keyboard = Get-CimAssociatedInstance -InputObject $vm -ResultClassName Msvm_Keyboard
        1..15 | ForEach-Object { Invoke-CimMethod -InputObject $keyboard -MethodName TypeKey -Arguments @{ keyCode = [uint32]13 } -ErrorAction SilentlyContinue | Out-Null; Start-Sleep 1 }
        $did.Started = $true; Save-State
    }
}

Write-Host "6. waiting for the machine (up to 90 minutes; to look: vmconnect localhost $Name)"
$until = (Get-Date).AddMinutes(90); $answered = $false
while (-not $answered -and (Get-Date) -lt $until) {
    Start-Sleep 20
    try { $out = & ssh.exe -i $key -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new -o "UserKnownHostsFile=$Folder\known_hosts" "Administrator@$guest" 'type C:\corpus\READY.txt' 2>$null } catch { $out = '' }
    $answered = "$out" -match 'ready'
}
if (-not $answered) { throw "The machine did not answer. Its screen shows why: vmconnect localhost $Name . Run this script again to go on waiting, or remove-hyperv.ps1 to start over. $answer still holds your password." }
Get-VMDvdDrive -VMName $Name | Remove-VMDvdDrive
if (Test-Path $answer) { Remove-Item $answer }
if (-not (Test-Path "$Folder\log.vhdx")) { New-VHD -Path "$Folder\log.vhdx" -SizeBytes 1GB -Dynamic | Out-Null; Add-VMHardDiskDrive -VMName $Name -Path "$Folder\log.vhdx" }
"$out" | Set-Content $ready
if ("$out" -notmatch 'failed steps: 0') { Write-Warning "Some steps inside the machine failed ($out). Which ones: C:\corpus\prepare.log in the machine. It is not to be used before that is settled." }
Write-Host @"
Done. The machine runs and answers at $guest.
Sign out of Windows and in again, so that the group membership of step 1 counts.
"@
