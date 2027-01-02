<#
The job runner of the Windows Server machine (README.md, "The server"). A job is a PowerShell script in jobs/ that loads this file:

    . "$PSScriptRoot\..\lab.ps1"
    Invoke-Job 'name' { ... }

Inside: New-TargetDisk, Connect-Disk, Invoke-Guest, Send-File, Receive-File, Stop-Machine, Stop-Hard, Start-Machine, Get-Volume-Image,
Read-Image. Each run starts from the checkpoint "jobs-ready", ends with the machine switched off at the clean one, and has a folder of its own in runs\ with host.log, every script that ran in
the machine with its output, and result.json. When a step passes its time limit: one screenshot, then the machine is cut off.

Only the machine corpus-server2025 is ever named. No image is attached to this PC: disks go to the machine, and vhdx.py reads the files.
#>
$ErrorActionPreference = 'Stop'
$Vm     = 'corpus-server2025'
# the fixtures folder is two above the repository unless CORPUS_FIXTURES names it
$Fixtures = if ($env:CORPUS_FIXTURES) { $env:CORPUS_FIXTURES } else { [IO.Path]::GetFullPath("$PSScriptRoot\..\..\..\..\..\..\..") }
$Base   = Join-Path $Fixtures 'machines\server2025'
$Clean  = 'clean-activated-2026-12-29'      # never changed, never deleted
$Ready  = 'jobs-ready'                      # Clean with the tools, running, no target attached (jobs\prepare.ps1)
$Tool   = "$Base\tool"
$Remote = 'Administrator@192.168.213.2'
$Ssh    = @('-i', "$env:USERPROFILE\.ssh\corpus-server2025", '-o', 'BatchMode=yes', '-o', 'LogLevel=ERROR', '-o', 'ConnectTimeout=5', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=6', '-o', "UserKnownHostsFile=$Base\known_hosts")
$Python = (Get-Command python.exe).Source
$script:Run = $null; $script:Step = 0; $script:Facts = [ordered]@{}

function Say($text) { $l = "$(Get-Date -Format "HH':'mm':'ss") $text"; Write-Host $l; if ($script:Run) { Add-Content "$script:Run\host.log" $l } }

function Invoke-Program($exe, [string[]]$arguments, [int]$limit, [string]$out) {
    # hidden, output to a file at once, so that the file is the live progress
    $quoted = $arguments | ForEach-Object { if ($_ -match '[\s"]') { '"' + $_.Replace('"', '\"') + '"' } else { $_ } }
    $p = Start-Process $exe -ArgumentList $quoted -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError "$out.err"
    $null = $p.Handle
    if (-not $p.WaitForExit($limit * 1000)) { try { $p.Kill() } catch {}; return 'timeout' }
    $p.WaitForExit(); $p.ExitCode
}

function Save-Screenshot($file) {
    $s = Get-CimInstance -Namespace root\virtualization\v2 -ClassName Msvm_ComputerSystem -Filter "Name='$((Get-VM -Name $Vm).Id)'"
    $v = Get-CimAssociatedInstance -InputObject $s -ResultClassName Msvm_VirtualSystemSettingData | Where-Object VirtualSystemType -eq 'Microsoft:Hyper-V:System:Realized'
    $m = Get-CimInstance -Namespace root\virtualization\v2 -ClassName Msvm_VirtualSystemManagementService
    $r = Invoke-CimMethod -InputObject $m -MethodName GetVirtualSystemThumbnailImage -Arguments @{ TargetSystem = $v; WidthPixels = [uint16]1024; HeightPixels = [uint16]768 }
    if (-not $r.ImageData) { Say "no screenshot (code $($r.ReturnValue))"; return }
    Add-Type -AssemblyName System.Drawing
    $b = [Drawing.Bitmap]::new(1024, 768, [Drawing.Imaging.PixelFormat]::Format16bppRgb565)
    $d = $b.LockBits([Drawing.Rectangle]::new(0, 0, 1024, 768), 'WriteOnly', $b.PixelFormat)
    [Runtime.InteropServices.Marshal]::Copy([byte[]]$r.ImageData, 0, $d.Scan0, 1024 * 768 * 2); $b.UnlockBits($d); $b.Save($file); $b.Dispose()
    Say "screenshot: $file"
}

function Stop-Hard { if ((Get-VM -Name $Vm).State -ne 'Off') { Stop-VM -Name $Vm -TurnOff -Force -WarningAction SilentlyContinue }; Say 'machine cut off' }
function Stop-Machine {
    Stop-VM -Name $Vm -Force -AsJob -WarningAction SilentlyContinue | Wait-Job -Timeout 120 | Out-Null
    if ((Get-VM -Name $Vm).State -ne 'Off') { Save-Screenshot "$script:Run\shutdown-hangs.png"; Stop-Hard; throw 'the machine did not shut down' }
    Say 'machine shut down'
}
function Wait-Guest([int]$limit = 180) {
    $until = (Get-Date).AddSeconds($limit); $o = "$script:Run\hello.txt"
    while ((Get-Date) -lt $until) {
        if ((Invoke-Program 'ssh.exe' ($Ssh + $Remote, "hostname; Set-Date ([datetime]::Parse('$((Get-Date).ToUniversalTime().ToString('o'))', `$null, 'RoundtripKind').ToLocalTime()) | Out-Null") 20 $o) -eq 0 -and (Get-Content $o -Raw) -match 'CORPUS2025') { Say 'machine answers'; return }
        Start-Sleep 1
    }
    Save-Screenshot "$script:Run\no-answer.png"; Stop-Hard; throw 'the machine does not answer'
}
function Start-Machine { Start-VM -Name $Vm; Wait-Guest }
function Restore-Machine($checkpoint = $Ready) {
    if ((Get-VM -Name $Vm).State -notin 'Off', 'Saved') { Stop-Hard }
    Restore-VMSnapshot -VMName $Vm -Name $checkpoint -Confirm:$false
    $s = Get-VMSnapshot -VMName $Vm -Name $checkpoint; $script:Facts.checkpoint = "$checkpoint $($s.Id)"
    Say "checkpoint $checkpoint"
}

function Send-File($from, $to) { $r = Invoke-Program 'scp.exe' ($Ssh + '-q', $from, "${Remote}:$to") 300 "$script:Run\scp.txt"; if ($r -ne 0) { throw "sending $from failed: $r $(Get-Content "$script:Run\scp.txt.err" -Raw)" } }
function Receive-File($from, $to) { $r = Invoke-Program 'scp.exe' ($Ssh + '-q', "${Remote}:$from", $to) 300 "$script:Run\scp.txt"; if ($r -ne 0) { throw "fetching $from failed: $r $(Get-Content "$script:Run\scp.txt.err" -Raw)" } }

function Invoke-Guest([Parameter(Mandatory)][string]$what, [Parameter(Mandatory)][scriptblock]$script, [int]$Limit = 120, [hashtable]$With = @{}, [switch]$May, [switch]$NoWait) {
    <# Runs the text of a script block in the machine and returns its output. $With: values, set as variables first. #>
    $script:Step++; $n = '{0:d2}-{1}' -f $script:Step, ($what -replace '[^\w.-]+', '-'); $f = "$script:Run\$n.ps1"
    $set = ($With.GetEnumerator() | Sort-Object Name | ForEach-Object { "`$$($_.Name) = " + $(if ($_.Value -is [string]) { "'" + $_.Value.Replace("'", "''") + "'" } else { "$($_.Value)" }) }) -join "`n"
    [IO.File]::WriteAllText($f, ". C:\corpus\guest.ps1`n$set`n$($script.ToString().Trim())`nexit 0`n", [Text.UTF8Encoding]::new($true))
    Send-File $f "C:/corpus/$n.ps1"
    $a = $Ssh + $Remote, "powershell -NoProfile -NonInteractive -File C:\corpus\$n.ps1"
    if ($NoWait) { Say "$what (left running)"; return Start-Process ssh.exe -ArgumentList ($a | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -NoNewWindow -PassThru -RedirectStandardOutput "$script:Run\$n.out" -RedirectStandardError "$script:Run\$n.err" }
    $t = Get-Date; $r = Invoke-Program 'ssh.exe' $a $Limit "$script:Run\$n.out"
    $e = "$(Get-Content "$script:Run\$n.out.err" -Raw)".Trim()
    Say ("{0}: exit {1}, {2:n1} s" -f $what, $r, ((Get-Date) - $t).TotalSeconds)
    if ($r -eq 'timeout') { Save-Screenshot "$script:Run\$n.png"; Stop-Hard; throw "$what passed its limit of $Limit s" }
    $o = @(Get-Content "$script:Run\$n.out")
    if ($r -ne 0 -and -not $May) { $o | Select-Object -Last 15 | ForEach-Object { Say "  | $_" }; throw "$what failed: $e" }
    $script:Facts["exit $n"] = $r
    $o
}

function Invoke-Steps($job, $lun, $letter = 'T', [int]$Limit = 300) {
    <# Steps of the job language (README.md) on the volume $letter, by the same job.exe as on the old machines. Its log is <job>.log. #>
    Copy-Item $job "$script:Run\"; $n = [IO.Path]::GetFileNameWithoutExtension($job); Send-File $job "C:/corpus/$n.job"
    Invoke-Guest "steps $n" -Limit $Limit -With @{ n = $n; letter = $letter } {
        New-Item -ItemType Directory -Force "C:\corpus\$n" | Out-Null
        $p = Start-Process C:\corpus\job.exe -ArgumentList '/folder', "${letter}:", "C:\corpus\$n.job", "C:\corpus\$n" -Wait -PassThru
        if ($p.ExitCode) { Get-Content "C:\corpus\$n\LOG.TXT" -Tail 5; throw "job.exe: $($p.ExitCode)" }
    } | Out-Null
    Receive-File "C:/corpus/$n/LOG.TXT" "$script:Run\$n.log"
}

function New-TargetDisk($name, [long]$bytes, [int]$sector = 512) {
    $f = "$script:Run\$name.vhdx"; New-VHD -Path $f -SizeBytes $bytes -Dynamic -BlockSizeBytes 1MB -LogicalSectorSizeBytes $sector -PhysicalSectorSizeBytes $sector | Out-Null; $f
}
function Connect-Disk($file) {
    <# Adds a disk of this run to the machine and returns the number of its place on the controller. #>
    if (-not (Resolve-Path $file).Path.StartsWith("$Base\runs\")) { throw "only disks in a run's folder: $file" }
    $d = Add-VMHardDiskDrive -VMName $Vm -ControllerType SCSI -ControllerNumber 0 -Path $file -Passthru; Say "disk $(Split-Path $file -Leaf) at $($d.ControllerLocation)"; $d.ControllerLocation
}
function Disconnect-Disk($file) { Get-VMHardDiskDrive -VMName $Vm | Where-Object Path -eq $file | Remove-VMHardDiskDrive; Say "disk $(Split-Path $file -Leaf) taken out" }

function Invoke-Vhdx { $o = & $Python -I "$PSScriptRoot\vhdx.py" @args 2>&1; if ($LASTEXITCODE) { throw "vhdx.py: $o" }; "$o" }
function Get-VolumeImage($disk, $name) {
    <# The volume of a disk that the machine no longer has, as a file with its hash in the record. #>
    $i = "$script:Run\$name.img"; $l = Invoke-Vhdx extract $disk $i; Say "$name.img: $l"; $script:Facts["image $name"] = $l; $i
}

function Receive-Volume($name, [int]$sector = 512) {
    <# The volume of a raw disk that the machine left as C:\corpus\<name>.disk #>
    $r = "$script:Run\$name.disk"; Receive-File "C:/corpus/$name.disk" $r; $i = "$script:Run\$name.img"; $l = Invoke-Vhdx cut $r $i $sector; Remove-Item $r
    Say "$name.img: $l"; $script:Facts["image $name"] = $l; $i
}
function Show-Raw($image, [string]$pattern = '^(version|log)') { & $Python -I "$PSScriptRoot\..\host\rawntfs.py" $image 2>&1 | Tee-Object "$image.raw.txt" | Where-Object { "$_" -match $pattern } | ForEach-Object { Say "  raw $_" } }

function Read-Image($image, $name, [ValidateSet('ro', 'child')]$Mode = 'ro', [int]$Sector = 512, [switch]$Again, [switch]$Keep, [switch]$May) {
    <# The server lists an image: a copy goes in, attached read-only or under a writable child; the copy is hashed before and after. Returns the view. #>
    $x = "$script:Run\$name-$Mode.vhdx"; if ($image -like '*.vhdx') { Copy-Item $image $x } else { $null = Invoke-Vhdx wrap $image $x $Sector }; Send-File $x "C:/corpus/$name-$Mode.vhdx"
    Remove-Item $x
    $o = Invoke-Guest "read $name $Mode" -With @{ name = $name; mode = $Mode; again = $(if ($Again) { 'again' } else { '' }); keep = [int][bool]$Keep } -Limit 180 -May:$May {
        Read-Disk $name $mode $again $keep
    }
    $o | Where-Object { $_ -match '^(!|read-only|parent)' } | ForEach-Object { Say "  $_" }
    $v = "$script:Run\$name-$Mode.view.jsonl"; if ($o -match '^listed ') { Receive-File "C:/corpus/$name-$Mode.jsonl" $v; $script:Facts["view $name $Mode"] = (Get-FileHash $v).Hash.ToLower(); $v }
    elseif (-not $May) { throw "the server does not list $name ($Mode)" }
}

function Compare-View($image, $view, [int]$Sector = 512, [string[]]$Job, [string]$Readers = 'records sleuthkit libfsntfs ntfs3', [switch]$May) {
    <# The view against the job and the outside readers (outside.sh); the text goes to <view>.check.txt #>
    $w = { '/mnt/' + $args[0].Substring(0, 1).ToLower() + $args[0].Substring(2).Replace('\', '/') }
    $a = '-d', 'Ubuntu', '-u', 'root', '--', 'env', "READERS=$(if ($Readers) { $Readers } else { "none" })", 'sh', (& $w "$PSScriptRoot\outside.sh"), (& $w $image), (& $w $view), "$Sector"
    foreach ($j in $Job) { $a += '--job', (& $w "$script:Run\$j.job"), (& $w "$script:Run\$j.log") }
    $also = $image -replace '\.img$', '.also.json'; if ($Job -and (Test-Path $also)) { $a += '--also', (& $w $also) }
    if (Test-Path "$PSScriptRoot\known-differences.tsv") { $a += '--ignore', (& $w "$PSScriptRoot\known-differences.tsv") }
    $t = $view -replace '\.view\.jsonl$', '.check.txt'; $r = Invoke-Program 'wsl.exe' $a 600 $t
    Get-Content $t | Select-Object -Last 12 | ForEach-Object { Say "  $_" }; $script:Facts["check $(Split-Path $t -Leaf)"] = $r
    if ($r -ne 0 -and -not $May) { throw "the comparison of $(Split-Path $view -Leaf) fails" }
}

function Invoke-Job([string]$name, [scriptblock]$body, [string]$From = $Ready) {
    $lock = [IO.File]::Open("$Base\lock", 'OpenOrCreate', 'ReadWrite', 'None')       # one run at a time
    try {
        $script:Run = "$Base\runs\$name-$(Get-Date -Format 'yyyyMMdd-HHmmss')"; New-Item -ItemType Directory $script:Run | Out-Null
        $script:Step = 0; $script:Facts = [ordered]@{ job = $name; started = (Get-Date).ToUniversalTime().ToString('o') }
        foreach ($f in @($MyInvocation.PSCommandPath; "$PSScriptRoot\lab.ps1"; "$PSScriptRoot\guest.ps1"; "$PSScriptRoot\vhdx.py"; "$Tool\ntfsref.exe"; "$Tool\job.exe") | Where-Object { $_ -and (Test-Path $_) }) { $script:Facts["sha256 $(Split-Path $f -Leaf)"] = (Get-FileHash $f).Hash.ToLower() }
        if ($MyInvocation.PSCommandPath) { Copy-Item $MyInvocation.PSCommandPath $script:Run }
        try { Restore-Machine $From; Start-Machine; & $body; $script:Facts.result = 'ok' }
        catch { $script:Facts.result = "failed: $_"; Say "FAILED: $_ $($_.InvocationInfo.PositionMessage -split "`n" | Select-Object -First 2)" }
        finally {
            try { Restore-Machine $Clean } catch { Say "after the run: $_"; $script:Facts.after = "$_" }
            $script:Facts.ended = (Get-Date).ToUniversalTime().ToString('o')
            $script:Facts | ConvertTo-Json -Depth 5 | Set-Content "$script:Run\result.json"
            Say "$($script:Facts.result): $script:Run"
        }
    } finally { $lock.Dispose() }
    if ($script:Facts.result -ne 'ok') { exit 1 }
}
