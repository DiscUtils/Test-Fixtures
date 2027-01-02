<#
Runs once INSIDE the Windows Server 2025 machine of the NTFS corpus, started by its answer file. Never on another computer.

It sets the network and SSH, and switches off what would write to the disks under test or change how they are written.
NTFS' own settings (short names, last access times, log version) stay at Windows' defaults: a job that needs another value sets it
and records it. The antivirus stays as Windows installs it. Everything is written to C:\corpus\: prepare.log, settings.json, and
READY.txt at the end.
#>
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'CORPUS2025') { throw 'This script is only for the corpus machine.' }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force C:\corpus | Out-Null
Start-Transcript C:\corpus\prepare.log -Append | Out-Null
$failed = @()
function Step($what, [scriptblock]$do) {
    Write-Host "== $what"
    try { $global:LASTEXITCODE = 0; & $do; if ($global:LASTEXITCODE) { throw "exit code $global:LASTEXITCODE" } } catch { Write-Host "FAILED: $_"; $script:failed += "$what`: $_" }
}

Step 'network: a fixed address' {
    $nic = Get-NetAdapter -Physical | Select-Object -First 1
    Set-NetIPInterface -InterfaceIndex $nic.ifIndex -AddressFamily IPv4 -Dhcp Disabled
    New-NetIPAddress -InterfaceIndex $nic.ifIndex -IPAddress 192.168.213.2 -PrefixLength 24 | Out-Null
}
Step 'SSH: only with the key, only from the host' {
    if (-not (Get-Service sshd -ErrorAction SilentlyContinue)) { Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0 | Out-Null }
    Set-Service sshd -StartupType Automatic; Start-Service sshd        # its first start writes the settings file
    $keys = 'C:\ProgramData\ssh\administrators_authorized_keys'
    Copy-Item "$here\key.pub" $keys -Force
    icacls.exe $keys /inheritance:r /grant '*S-1-5-32-544:F' '*S-1-5-18:F' | Out-Null
    $c = 'C:\ProgramData\ssh\sshd_config'
    @('PasswordAuthentication no') + (Get-Content $c | Where-Object { $_ -notmatch '^\s*PasswordAuthentication' }) | Set-Content $c -Encoding ascii
    New-ItemProperty -Path HKLM:\SOFTWARE\OpenSSH -Name DefaultShell -Value 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Force | Out-Null
    Get-NetFirewallRule -Name '*OpenSSH*' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -Name corpus-ssh -DisplayName 'SSH from the host' -Direction Inbound -Protocol TCP -LocalPort 22 -RemoteAddress 192.168.213.1 -Action Allow -Profile Any | Out-Null
    Restart-Service sshd
}

# ---- nothing touches a disk unless a job asks ----
Step 'no automatic mounting, new disks stay offline' {
    'automount disable', 'automount scrub', 'san policy=OfflineAll' | Set-Content C:\corpus\diskpart.txt -Encoding ascii
    diskpart.exe /s C:\corpus\diskpart.txt | Out-Null
}
Step 'no check at start' { chkntfs.exe /x C: | Out-Null }
Step 'no trim' { fsutil.exe behavior set disabledeletenotify 1 | Out-Null }
foreach ($t in '\Microsoft\Windows\Defrag\ScheduledDefrag', '\Microsoft\Windows\Chkdsk\ProactiveScan', '\Microsoft\Windows\Chkdsk\SyspartRepair',
        '\Microsoft\Windows\Data Integrity Scan\Data Integrity Scan', '\Microsoft\Windows\DiskCleanup\SilentCleanup') {
    Step "task off: $t" { $n = Split-Path $t -Leaf; $p = (Split-Path $t) + '\'; if (Get-ScheduledTask -TaskName $n -TaskPath $p -ErrorAction SilentlyContinue) { Disable-ScheduledTask -TaskName $n -TaskPath $p | Out-Null } else { Write-Host '   not there' } }
}
# search, shadow copies, link tracking, updates (the build must stay the same), printing, background tuning
foreach ($s in 'WSearch', 'VSS', 'swprv', 'TrkWks', 'defragsvc', 'wuauserv', 'UsoSvc', 'Spooler', 'SysMain') {
    Step "service off: $s" { if (Get-Service $s -ErrorAction SilentlyContinue) { Stop-Service $s -Force -ErrorAction SilentlyContinue; Set-Service $s -StartupType Disabled } else { Write-Host '   not there' } }
}
Step 'role: Data Deduplication' { Install-WindowsFeature FS-Data-Deduplication | Out-Null }

# ---- a record of the machine as it is ----
Step 'record' {
    $v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    [ordered]@{
        product = $v.ProductName; edition = $v.EditionID; type = $v.InstallationType; build = "$($v.CurrentBuild).$($v.UBR)"
        ntfs_driver = (Get-Item C:\Windows\System32\drivers\ntfs.sys).VersionInfo.ProductVersion
        filesystem_registry = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem | Select-Object * -ExcludeProperty PS*
        fsutil = [ordered]@{ lastaccess = "$(fsutil.exe behavior query disablelastaccess)"; short_names = "$(fsutil.exe behavior query disable8dot3)"; trim = "$(fsutil.exe behavior query disabledeletenotify)"; bugcheck = "$(fsutil.exe behavior query bugcheckoncorrupt)" }
        failed_steps = $failed
    } | ConvertTo-Json -Depth 4 | Set-Content C:\corpus\settings.json
}
"ready; failed steps: $($failed.Count)" | Set-Content C:\corpus\READY.txt
Stop-Transcript | Out-Null
Restart-Computer -Force
