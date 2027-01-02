<# The server job of Phase 2: builds the closed designs and reads any stored image (.corpus-work/ntfs/p2/server.md).

     jobs/p2.ps1 -Build SLUG,... [-Read SLUG,...] [-Designs FOLDER] [-Out FOLDER]

   -Build: design <Designs>/SLUG.json with "closed": {"writer": "server2025", "job": REPOPATH} and "server": {"bytes" (of the volume), "sector", "format",
           "label", "end": "close"|"cut"|"cut-open"|"cut-close", "registry": {}}: format, the job's steps, close or cut, image, reading. With "base": SLUG the job works on
           <Out>/images/SLUG.img, a volume that another system made, and nothing is formatted.
   -Read:  <Out>/images/SLUG.img, an NTFS volume that another way made, or SLUG.vhdx and SLUG.sha256, which host/gptdisk.py
           makes of a volume above 2 TiB (listing and chkdsk only, no comparison): reading only; mode "child" if the design says "read": "child" or the log is not clean.
   A job line `tool "-" COMMAND` runs COMMAND in the guest (the volume is T:, written {T}) as the user of the session,
   `tool "system" COMMAND` as LocalSystem; only Windows' own programs and PowerShell cmdlets. Its output is in the job log.
   `tool "script" catalog/ntfs/jobs/NAME.ps1` runs that file as LocalSystem after server/forms.ps1 (calls of Windows without a cmdlet); the job log
   has the SHA-256 of both (line ends as LF). `limit=SECONDS` in front of a tool step, else 300.
   end "cut": the machine is switched off right after the job's last step, a flush. "cut-open": the same with the last script still running, its files
   open: it writes READY to C:\corpus\ready and waits. "cut-close": cut-open, then the machine starts again, mounts the volume and closes it in order.
   Results: <Out>/reads/SLUG/ (replaced) and, for a built one, <Out>/images/SLUG.img and SLUG.log. Each slug starts from a restored checkpoint.
   Differences, chkdsk codes and a refusal, hang or crash on an image are findings; exit code 1 only if a slug could not be built or read at all.
   Self-check: the hash of the stored image is compared with the one in the run's result.json. #>
param([string[]]$Build, [string[]]$Read, [string]$Designs, [string]$Out)
. "$PSScriptRoot\..\lab.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..\..\..\..\..").Path
$Designs = if ($Designs) { (Resolve-Path $Designs).Path } else { "$repo\catalog\ntfs\designs" }
if (-not $Out) { $Out = "$repo\.corpus-work\ntfs\p2" }
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)
$settings = 'NtfsDisable8dot3NameCreation', 'NtfsDisableLastAccessUpdate', 'NtfsDisableLfsUpgrade', 'NtfsDisableCompression', 'NtfsMftZoneReservation', 'NtfsAllowExtendedCharacterIn8dot3Name'   # rules.md section 4

$toolLine = '^\s*(?:(?:may|limit=\d+)\s+)*tool\b'
$toolProgram = '(?:(?:cipher|fsutil|compact|icacls|fltmc)\b|[A-Z][a-z]+-[A-Za-z0-9]+\b|\[IO\.File\]::)'
# everything that can be wrong with the arguments is found before the machine is started
$items = @(
    foreach ($s in $Build) { if ($s) { @{ slug = $s; build = $true } } }
    foreach ($s in $Read) { if ($s) { @{ slug = $s; build = $false } } }
)
if (-not $items) { throw 'nothing to do: -Build SLUG,... or -Read SLUG,...' }
foreach ($it in $items) {
    $s = $it.slug
    if ($s -notmatch '^\w[\w.-]*$') { throw "not a slug: $s" }
    $d = Get-Content "$Designs\$s.json" -Raw | ConvertFrom-Json; $it.design = $d
    $it.job = if ($d.closed.job) { "$repo\$($d.closed.job)" }
    if ($it.build) {
        $v = $d.server
        if (-not $v -or -not $it.job -or $d.closed.writer -ne 'server2025') { throw "$s`: not a closed design of server2025" }
        if ($v.end -notin 'close', 'cut', 'cut-close', 'cut-open' -or -not ($v.bytes -gt 0) -or $v.sector -notin 512, 4096) { throw "$s`: server.bytes, .sector (512, 4096) or .end (close, cut, cut-open, cut-close) is wrong" }
        if ($v.label -notmatch '^[\w-]{0,32}$') { throw "$s`: a label of letters, digits, _ and -" }
        if ($v.base -and -not (Test-Path "$Out\images\$($v.base).img")) { throw "no image $Out\images\$($v.base).img" }
        foreach ($r in $v.registry.PSObject.Properties) { if ($r.Name -notin $settings) { throw "$s`: not a setting of rules.md section 4: $($r.Name)" } }
        $steps = @(Get-Content $it.job | Where-Object { $_ -match '^\s*[^#\s]' -and $_ -notmatch '^\s*(job|signature)\s' })
        if ($steps -match '^\s*((may|limit=\d+)\s+)*(base|query|close|cut)\b') { throw "$s`: base, query, close and cut are not steps of the server's job (server.end says how it ends)" }
        $it.tool = [bool]($steps -match $toolLine)
        foreach ($l in ($steps -match $toolLine)) {
            if ($l -cmatch "$toolLine\s+`"script`"\s+(catalog/ntfs/jobs/[\w.-]+\.ps1)\s*$") { if (Test-Path "$repo\$($Matches[1])") { continue }; throw "$s`: no script $($Matches[1])" }
            if (-not ($l -cmatch "$toolLine\s+`"(-|system)`"\s+$toolProgram")) { throw "$s`: a tool step is tool `"-`" or `"system`" and one of Windows' own programs or cmdlets: $l" }
        }
        if ($v.end -eq 'cut' -and $steps[-1] -notmatch '^\s*((may|limit=\d+)\s+)*flush\s') { throw "$s`: a job that is cut ends with flush" }
    } elseif (-not (Test-Path "$Out\images\$s.img") -and -not (Test-Path "$Out\images\$s.vhdx")) { throw "no image $Out\images\$s.img" }
}

function Fresh { Restore-Machine; Start-Machine }

function Get-Uptime { [long](Invoke-Guest 'uptime' -Limit 30 { [Environment]::TickCount64 } | Select-Object -Last 1) }

function Get-Build { Invoke-Guest 'build of the server' { $k = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "$($k.CurrentBuild).$($k.UBR)" } }

function Read-Guarded($image, $slug, $mode, $sector) {
    <# The view, or what the server made of the image instead: refused at once, hang or crash after twice from a fresh start (rules.md section 3). #>
    $seen = @()
    foreach ($try in 1, 2) {
        $up = Get-Uptime
        try { return @{ view = (Read-Image $image $slug $mode $sector -Again); seen = $seen } }
        catch {
            $why = "$_"; Say "  no view: $why"
            $kind = if ($why -match 'passed its limit') { 'hang' } else { try { if ((Get-Uptime) -lt $up) { 'crash' } else { 'refused' } } catch { 'crash' } }
            $seen += "try $try`: $kind`: $why"
            if ($kind -eq 'refused') { return @{ observation = 'refused'; seen = $seen } }
            Fresh
            if ($try -eq 2) { return @{ observation = $(if ($seen[0] -match ": $kind`:") { $kind } else { 'hang-or-crash' }); seen = $seen } }
        }
    }
}

function Test-Chkdsk($slug, $mode, $folder) {
    <# chkdsk without /f on the copy that was read, attached read-only (rules.md section 3) #>
    try {
        $o = Invoke-Guest "chkdsk $slug" -May -Limit 300 -With @{ f = "C:\corpus\$slug-$mode.vhdx" } {
            $k = [int](Invoke-Checked $ref attach $f ro)
            try { $null = Open-Volume $k 'V'; Invoke-Native chkdsk V: | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent|Progress|Stage: +\d' }; "chkdsk exit code $LASTEXITCODE" }
            catch { "chkdsk did not run: $_" } finally { Invoke-Checked $ref detach $f }
        }
        $code = if (($o -join "`n") -match 'chkdsk exit code (-?\d+)') { $Matches[1] } else { 'none' }
    } catch { $o = "$_"; $code = 'aborted'; Fresh }
    $o | Set-Content "$folder\chkdsk.txt"; $code | Set-Content "$folder\chkdsk.exit"; Say "  chkdsk: $code"
}

function Invoke-ToolStep($line, $lun) {
    <# One `tool` line of a job in the guest. Returns @{ code; out }. A command that fails stops the job unless the line says may. #>
    $null = $line -match '^\s*((?:(?:may|limit=\d+)\s+)*)tool\s+"(-|system|script)"\s+(.*)$'
    $prefix = $Matches[1]; $who = $Matches[2]; $cmd = $Matches[3].Trim().Replace('{T}', 'T'); $may = $prefix -match '\bmay\b'
    $limit = if ($prefix -match 'limit=(\d+)') { [int]$Matches[1] } else { 300 }; $said = @()
    if ($who -eq 'script') {
        $text = foreach ($f in "$PSScriptRoot\..\forms.ps1", "$repo\$cmd") {
            $x = [IO.File]::ReadAllText($f).Replace("`r`n", "`n"); $x
            $said += "script $(Split-Path $f -Leaf) sha256 $([Convert]::ToHexStringLower([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($x))))"
        }
        $s = "$script:Run\script.ps1"; [IO.File]::WriteAllText($s, ($text -join "`n"), [Text.UTF8Encoding]::new($true)); Send-File $s 'C:/corpus/script.ps1'; $who = 'system'; $cmd = '. C:\corpus\script.ps1'
    }
    $stays = [int]($script:stay -and $said.Count)
    $o = Invoke-Guest "tool $who" -Limit $limit -With @{ who = $who; cmd = $cmd; stays = $stays } {
        $f = 'C:\corpus\tool.ps1'
        [IO.File]::WriteAllText($f, "`$ErrorActionPreference = 'Stop'`ntry { `$global:LASTEXITCODE = 0; & {`n$cmd`n} 2>&1 | ForEach-Object { `"`$_`" }; `"tool exit `$LASTEXITCODE`" } catch { `"`$_ `$(`$_.InvocationInfo.PositionMessage)`"; 'tool exit 1' }`n", [Text.UTF8Encoding]::new($true))
        if ($who -eq 'system') {
            $a = New-ScheduledTaskAction -Execute cmd.exe -Argument '/c powershell -NoProfile -NonInteractive -File C:\corpus\tool.ps1 > C:\corpus\tool.out 2>&1'
            $null = Register-ScheduledTask -TaskName corpustool -Action $a -User SYSTEM -RunLevel Highest -Force
            Remove-Item C:\corpus\tool.out -ErrorAction SilentlyContinue
            Remove-Item C:\corpus\ready -ErrorAction SilentlyContinue; Start-ScheduledTask corpustool
            if ($stays) { for ($i = 0; $i -lt 14400 -and -not (Test-Path C:\corpus\ready); $i++) { Start-Sleep -Milliseconds 250; if ((Get-ScheduledTask corpustool).State -eq 'Ready') { break } }; Get-Content C:\corpus\tool.out; if (Test-Path C:\corpus\ready) { 'tool exit 0' } else { 'tool exit 1' }; return }
            for ($i = 0; $i -lt 14400; $i++) { Start-Sleep -Milliseconds 250; if ((Get-ScheduledTask corpustool).State -eq 'Ready' -and (Get-Content C:\corpus\tool.out -ErrorAction SilentlyContinue) -match '^tool exit ') { break } }
            Unregister-ScheduledTask corpustool -Confirm:$false
            Get-Content C:\corpus\tool.out
        } else { powershell -NoProfile -NonInteractive -File $f }
    }
    $o = $said + @($o)
    $code = if (($o -join "`n") -match '(?m)^tool exit (-?\d+)') { [int]$Matches[1] } else { -1 }
    $o | ForEach-Object { Say "  tool| $_" }
    if ($code -ne 0 -and -not $may) { throw "tool step failed ($code): $cmd" }
    @{ code = $code; out = $o }
}

function Invoke-JobSteps($job, $lun) {
    <# The job's steps in order: job.exe runs what lies between tool lines. One log <job>.log with the numbers of the whole job. #>
    $all = @(Get-Content $job -Encoding utf8)
    if (-not ($all -match $toolLine)) { Invoke-Steps $job $lun; return }
    $n = [IO.Path]::GetFileNameWithoutExtension($job); $dir = "$script:Run\segments"; New-Item -ItemType Directory -Force $dir | Out-Null
    Copy-Item $job "$script:Run"
    $log = [Collections.Generic.List[string]]::new(); $buffer = [Collections.Generic.List[string]]::new(); $script:no = 0; $script:seg = 0
    $run = {
        if ($buffer.Count) {
            $script:seg++; $name = "$n-part$($script:seg)"; $f = "$dir\$name.job"; [IO.File]::WriteAllLines($f, $buffer)
            Invoke-Steps $f $lun
            $base = $script:no
            foreach ($ll in (Get-Content "$script:Run\$name.log" -Encoding utf8)) {
                if ($ll -match '^(.*? (?:START|END) )(\d+)( .*)$') { $k = $base + [int]$Matches[2]; $log.Add("$($Matches[1])$k$($Matches[3])"); if ($k -gt $script:no) { $script:no = $k } } else { $log.Add($ll) }
            }
            $buffer.Clear()
        }
    }
    foreach ($l in $all) {
        if ($l -match $toolLine) {
            . $run
            $script:no++; $log.Add("T START $($script:no) $($l.Trim())")
            $r = Invoke-ToolStep $l $lun
            foreach ($x in $r.out) { $log.Add("T OUTPUT $x") }
            $log.Add("T END $($script:no) error=0 exit=$($r.code) ms=0")
        } elseif ($l -match '^\s*[^#\s]' -and $l -notmatch '^\s*(job|signature)\s') { $buffer.Add($l) }
    }
    . $run
    [IO.File]::WriteAllLines("$script:Run\$n.log", $log)
}

function Build-Volume($it) {
    <# Returns the image in the run's folder and the job's log beside it. #>
    $s = $it.slug; $v = $it.design.server; $n = [IO.Path]::GetFileNameWithoutExtension($it.job)
    if ($v.registry.PSObject.Properties.Name) {
        $set = ($v.registry.PSObject.Properties | ForEach-Object { "Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem $($_.Name) $([long]$_.Value) -Type DWord" }) -join "`n"
        $null = Invoke-Guest "settings $s" ([scriptblock]::Create($set)); Stop-Machine; Start-Machine
    }
    if ($v.base) { $d = "$script:Run\$s.vhdx"; $null = Invoke-Vhdx wrap "$Out\images\$($v.base).img" $d $v.sector; $lun = Connect-Disk $d }
    else { $d = New-TargetDisk $s ([long]$v.bytes + 1MB) $v.sector; $lun = Connect-Disk $d }     # the partition starts at 1 MiB
    if (-not $v.base) { $null = Invoke-Guest "format $s" -With @{ lun = $lun; label = "$($v.label)"; opt = "$($v.format)" } { New-Volume2 $lun $label @($opt.Split(' ') | Where-Object { $_ }) } }
    $script:built = Get-Build
    # a volume that was never closed since format is still version 1.2
    $null = Invoke-Guest 'close and open' -With @{ lun = $lun; base = "$($v.base)" } { if (-not $base) { Close-Volume T $lun }; $null = Open-Volume (Get-Lun $lun).Number T -Write }
    $script:stay = $v.end -in 'cut-open', 'cut-close'
    Invoke-JobSteps $it.job $lun
    if ($v.end -eq 'cut-close') {
        Stop-Hard; Start-Machine
        $null = Invoke-Guest "mount after the cut and close $s" -With @{ lun = $lun } { $null = Open-Volume (Get-Lun $lun).Number T -Write; Get-ChildItem T:\ | Out-Null; Start-Sleep 5; Close-Volume T $lun }
    } elseif ($v.end -in 'cut', 'cut-open') { Stop-Hard } else { $null = Invoke-Guest "close $s" -With @{ lun = $lun } { Close-Volume T $lun } }
    Disconnect-Disk $d; $i = Get-VolumeImage $d $s
    # the reader starts from a machine that never had the volume nor the settings
    # a tool step may leave keys in the machine (cipher): read it with none of them
    if ($v.end -like 'cut*' -or $v.registry.PSObject.Properties.Name -or $it.tool) { Fresh }
    $i
}

Invoke-Job p2 {
    $bad = @(); $first = $true
    foreach ($it in $items) {
        $s = $it.slug; $clock = [Diagnostics.Stopwatch]::StartNew(); Say "---- $s ($(if ($it.build) { 'build' } else { 'read' }))"
        try {
            if (-not $first) { Fresh }; $first = $false
            $folder = "$Out\reads\$s"; if (Test-Path $folder) { Remove-Item $folder -Recurse -Force }
            New-Item -ItemType Directory -Force $folder, "$Out\images" | Out-Null
            $n = if ($it.job) { [IO.Path]::GetFileNameWithoutExtension($it.job) }
            if ($it.build) {
                Remove-Item "$Out\images\$s.img", "$Out\images\$s.log" -ErrorAction SilentlyContinue
                $i = Build-Volume $it; $sector = [int]$it.design.server.sector; $mode = if ($it.design.server.end -in 'cut', 'cut-open') { 'child' } else { 'ro' }
                $null = Invoke-Vhdx copy $i "$Out\images\$s.img"; Copy-Item "$script:Run\$n.log" "$Out\images\$s.log"; $script:built | Set-Content "$folder\build.txt"
            } elseif (-not (Test-Path "$Out\images\$s.img")) {
                Copy-Item "$Out\images\$s.sha256" "$folder\image.sha256"
                Send-File "$PSScriptRoot\..\guest.ps1" 'C:/corpus/guest.ps1'      # the machine's own copy may be older than the rule not to copy a disk of terabytes
                $r = Read-Guarded "$Out\images\$s.vhdx" $s child 512; 'child' | Set-Content "$folder\mode"; Get-Build | Set-Content "$folder\build.txt"
                if ($r.seen) { $r.seen | Set-Content "$folder\tries.txt" }; if ($r.view) { Copy-Item $r.view "$folder\view.jsonl" } else { $r.observation | Set-Content "$folder\observation.txt"; Say "  observation: $($r.observation)" }
                Test-Chkdsk $s child $folder; continue
            } else {
                $i = "$script:Run\$s.img"; $null = Invoke-Vhdx copy "$Out\images\$s.img" $i
                $sector = $it.design.configuration.sector_size; if (-not $sector) { $sector = $it.design.server.sector }; if (-not $sector) { $sector = 512 }
                $mode = if ($it.design.read -eq 'child' -or $it.design.server.end -in 'cut', 'cut-open') { 'child' } else { 'ro' }
            }
            $hash = (Get-FileHash $i).Hash.ToLower(); $script:Facts["sha256 $s"] = $hash
            if ((Get-FileHash "$Out\images\$s.img").Hash.ToLower() -ne $hash) { throw 'the stored image is not the image that is read' }
            $hash | Set-Content "$folder\image.sha256"
            $jobs = @()
            if ($it.job -and (Test-Path "$Out\images\$s.log")) {
                Copy-Item $it.job "$script:Run\"; Copy-Item "$Out\images\$s.log" "$script:Run\$n.log" -Force; Copy-Item "$Out\images\$s.log" "$folder\$n.log"; $jobs = @($n)
            }
            Show-Raw $i; $raw = @(Get-Content "$i.raw.txt" -ErrorAction SilentlyContinue)
            $unclean = [bool]($raw -match '^log .*NOT clean$'); $old = [bool]($raw -match '^version 1\.2 '); Copy-Item "$i.raw.txt" "$folder\raw.txt"
            # rules.md section 3: a read-only listing only when the log is clean. One that was never set up (mkntfs) is refused read-only (ERROR_WRITE_PROTECT)
            if ($mode -eq 'ro' -and $unclean) { $mode = 'child'; Say '  the log is not clean: read in a writable child' }
            $mode | Set-Content "$folder\mode"
            if (-not $it.build) { Get-Build | Set-Content "$folder\build.txt" }

            $r = Read-Guarded $i $s $mode $sector
            if ($r.seen) { $r.seen | Set-Content "$folder\tries.txt" }
            if (-not $r.view) {
                $r.observation | Set-Content "$folder\observation.txt"; Say "  observation: $($r.observation)"
                if ($r.observation -eq 'refused') { Test-Chkdsk $s $mode $folder }
            } else {
                Copy-Item $r.view "$folder\view.jsonl"
                if ($old -and $mode -eq 'child') { 'listed after the server''s upgrade of a version 1.2 volume (S4)' | Set-Content "$folder\upgraded" }
                $after = $null
                if ($mode -eq 'child') { try { $after = Receive-Volume "$s-after" $sector; Show-Raw $after; Copy-Item "$after.raw.txt" "$folder\after.raw.txt" } catch { Say "  no volume afterwards: $_"; "$_" | Set-Content "$folder\no-after.txt" } }
                # readers that do not replay a log or upgrade a volume get the volume as the mount left it
                $of = $i; $readers = 'records sleuthkit libfsntfs ntfs3'
                if ($mode -eq 'child' -and ($unclean -or $old)) { if ($after) { $of = $after } else { $readers = '' } }
                "$(if (-not $readers) { 'none' } elseif ($of -eq $i) { 'the image' } else { 'the volume after the mount' })" | Set-Content "$folder\readers-read.txt"
                Compare-View $of $r.view $sector -Job $jobs -Readers $readers -May
                $stem = $r.view -replace '\.view\.jsonl$'
                Copy-Item "$stem.check.txt" "$folder\check.txt"; $script:Facts["check $(Split-Path $stem -Leaf).check.txt"] | Set-Content "$folder\check.exit"
                foreach ($x in 'records', 'sleuthkit', 'libfsntfs', 'ntfs3') { if (Test-Path "$stem.$x.json") { Copy-Item "$stem.$x.json" "$folder\$x.json" } }
                Test-Chkdsk $s $mode $folder
            }
        } catch {
            $bad += $s; Say "  FAILED $s`: $_ $($_.InvocationInfo.PositionMessage -split "`n" | Select-Object -First 2)"; "$_" | Set-Content "$Out\reads\$s\failed.txt" -ErrorAction SilentlyContinue
            $first = $false
        }
        $t = [int]$clock.Elapsed.TotalSeconds; $script:Facts["seconds $s $(if ($it.build) { 'build' } else { 'read' })"] = $t; Say "  $s`: $t s"
        if (Test-Path "$Out\reads\$s") { $t | Set-Content "$Out\reads\$s\seconds" }
    }
    if ($bad) { throw "not done: $bad" }
}
