<# The server job of the ReFS catalog: writes the volumes of closed designs and lists staged images.

     refs.ps1 [-Build SLUG,...] [-Read SLUG,...] [-Out FOLDER]        takes the machine's lock itself; PowerShell 7

   -Build: design catalog/refs/designs/SLUG.json with "closed".job and "server": {"bytes" (of the disk; the partition starts at 1 MiB), "sector", "format"
           (the options of format.com), "label" (CORPUS where it is not given, "" for none), "end": "close" | "cut" | "fixboot"}. All volumes of one call are written in one start of the machine; what stands behind the
           line "---" in the jobs of the cut ones runs last, one volume right after the other, and then the machine is switched off.
           Results: <Out>/images/SLUG.img (the bare volume) and SLUG.log.
   -Read:  <Out>/stage/SLUG.vhdx and SLUG.sha256 (scripts/stage.py made them from the stored image), listed read-only and under a throwaway child.
           Results: <Out>/reads/SLUG/: image.sha256, build.txt, and per mode (ro, child) view-MODE.jsonl or refused-MODE.txt; after.img of a cut disk's child.
   A refusal, hang or crash is a finding. Exit code 1 only when a slug could not be written or read at all. The library is corpus-ntfs' lab.ps1. #>
param([string[]]$Build, [string[]]$Read, [string]$Out)
$Build = @($Build -split ',' | Where-Object { $_ }); $Read = @($Read -split ',' | Where-Object { $_ })
$repo = [IO.Path]::GetFullPath("$PSScriptRoot\..\..\..\.."); if (-not $env:CORPUS_FIXTURES) { $env:CORPUS_FIXTURES = [IO.Path]::GetFullPath("$repo\..\..") }
$lab = @("$PSScriptRoot\..\..\corpus-ntfs\machines\server\lab.ps1", "$repo\..\ntfs-catalog\.claude\skills\corpus-ntfs\machines\server\lab.ps1") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $lab) { throw 'corpus-ntfs with its machine scripts is not here' }; . $lab
if (-not $Out) { $Out = "$repo\.corpus-work\refs\p2" }; $program = "$Base\refs-tool\refsref.exe"
foreach ($d in 'images', 'reads', 'stage') { New-Item -ItemType Directory -Force "$Out\$d" | Out-Null }
$design = @{}; foreach ($s in $Build + $Read) { if ($s -notmatch '^[\w-]+$') { throw "not a slug: $s" }; $design[$s] = Get-Content "$repo\catalog\refs\designs\$s.json" -Raw | ConvertFrom-Json }
foreach ($s in $Build) { if ($design[$s].server.end -notin 'close', 'cut', 'fixboot') { throw "$s`: server.end" } }
foreach ($s in $Read) { if (-not (Test-Path "$Out\stage\$s.vhdx")) { throw "not staged: $s" } }
$lock = "$Fixtures\staging-windows\vm.lock"
for ($i = 0; ; $i++) { try { New-Item -ItemType Directory $lock -ErrorAction Stop | Out-Null; break } catch { if ($i -ge 40) { throw "the machine is taken: $(Get-Content "$lock\owner" -ErrorAction SilentlyContinue)" }; Start-Sleep 15 } }
Set-Content "$lock\owner" "refs (worktrees\refs, refs.ps1), $(Get-Date -Format s)"

function Fresh { Restore-Machine; Start-Machine; Send-File $program 'C:/corpus/' }
function Out-Log { process { Say "  $_" } }
$letters = @{}
function Take($s, $d) {
    Disconnect-Disk $d; $i = Get-VolumeImage $d $s; Remove-Item "$Out\images\$s.img", "$Out\images\$s.log" -ErrorAction SilentlyContinue
    $null = Invoke-Vhdx copy $i "$Out\images\$s.img"; Copy-Item "$script:Run\$s.log" "$Out\images\$s.log"; Remove-Item $i, $d
}
function Build-All {
    $disk = @{}; $lun = @{}; $free = [Collections.Queue]::new([string[]]('K L M N O P Q R'.Split(' ')))
    foreach ($s in $Build) {
        $v = $design[$s].server; $disk[$s] = if ($v.then) { Copy-Item "$Out\stage\$s.first.vhdx" "$script:Run\$s.vhdx"; "$script:Run\$s.vhdx" } else { New-TargetDisk $s ([long]$v.bytes) $v.sector }; $lun[$s] = Connect-Disk $disk[$s]; $letters[$s] = if ($v.end -eq 'cut') { $free.Dequeue() } else { 'T' }
        Send-File "$repo\$($design[$s].closed.job)" "C:/corpus/$s.job"
        $log = Invoke-Guest "write $s" -Limit 400 -With @{ lun = $lun[$s]; L = $letters[$s]; opt = "$(if ($null -eq $v.label) { '/V:CORPUS ' } elseif ($v.label) { "/V:$($v.label) " })/Y /Q $($v.format)"; s = $s; end = $v.end; part = $(if ($v.then) { 2 } elseif ($v.end -eq 'cut') { 1 } else { 0 }) } {
            $d = Get-Lun $lun; Set-Disk $d.Number -IsOffline $false; Set-Disk $d.Number -IsReadOnly $false; 
            if ($part -eq 2) { Start-Sleep 2; $q = Get-Partition $d.Number | Select-Object -First 1; if ("$($q.DriveLetter)" -ne $L) { $q | Set-Partition -NewDriveLetter $L }; $null = [IO.Directory]::GetFiles("${L}:\"); Start-Sleep 3; "# mounted for writing, $((Invoke-Native fsutil fsinfo refsinfo "${L}:" | Where-Object { $_ -match 'REFS Version' }) -replace '\s+', ' ')" }
            else {
            Initialize-Disk $d.Number -PartitionStyle MBR
            New-Partition $d.Number -Offset 1MB -UseMaximumSize -MbrType IFS | Set-Partition -NewDriveLetter $L
            $o = Invoke-Native cmd /c "echo Y| format.com ${L}: $opt 2>&1"; if ($LASTEXITCODE) { $o; throw "format: $LASTEXITCODE" }
            "# format.com ${L}: $opt" }
            Invoke-Checked C:\corpus\refsref.exe run "C:\corpus\$s.job" "${L}:" $s $part
            if ($end -ne 'cut') { Invoke-Checked C:\corpus\refsref.exe close "\\.\${L}:" }
            if ($end -eq 'fixboot') {
                $p = Get-Partition -DriveLetter $L; $h = [IO.File]::Open("\\.\PhysicalDrive$($d.Number)", 'Open', 'ReadWrite', 'ReadWrite'); $b = New-Object byte[] 4096
                $h.Position = $p.Offset; $null = $h.Read($b, 0, 512); $n = [BitConverter]::ToInt64($b, 0x18)
                foreach ($o in $p.Offset, ($p.Offset + ($n - 1) * 512)) { $h.Position = $o; $h.Write((New-Object byte[] 512), 0, 512); "# boot sector at $($o - $p.Offset) made zero" }; $h.Flush()
                $h.Dispose(); $null = New-Item -ItemType Directory -Force C:\bk; $o = Invoke-Native cmd /c "refsutil fixboot ${L}: 3 14 4096 -w C:\bk -x 2>&1"; "# refsutil fixboot $LASTEXITCODE $($o -join ' / ')"
            }
            if ($end -ne 'cut') {
                # a program of its own with a limit: on ReFS 1.2 this call has hung for good. The volume is dismounted already, so the disk may also go as it is
                $q = Start-Process powershell.exe -ArgumentList '-NoProfile', '-NonInteractive', '-Command', "Set-Disk $($d.Number) -IsOffline `$true" -PassThru -WindowStyle Hidden
                "# offline: $(if ($q.WaitForExit(20000)) { 'yes' } else { 'not within 20 s, disk removed as it was' })"
            }
        }
        $log | Set-Content "$script:Run\$s.log"; $log | Select-Object -Last 3 | Out-Log
        if ($v.end -ne 'cut') { Take $s $disk[$s] }
    }
    $cut = @($Build | Where-Object { $design[$_].server.end -eq 'cut' })
    if ($cut) {
        $o = Invoke-Guest 'the last steps' -Limit 200 -With @{ all = (($cut | ForEach-Object { "$_=$($letters[$_])" }) -join ',') } { foreach ($x in $all.Split(',')) { $s, $L = $x.Split('='); "== $s"; Invoke-Checked C:\corpus\refsref.exe run "C:\corpus\$s.job" "${L}:" $s 2 } }
        Stop-Hard; $o | Out-Log; $now = $null; foreach ($l in $o) { if ($l -match '^== (.*)') { $now = $Matches[1]; Add-Content "$script:Run\$now.log" '---' } else { Add-Content "$script:Run\$now.log" $l } }; foreach ($s in $cut) { Add-Content "$script:Run\$s.log" '# the machine was switched off' }
    }
    foreach ($s in $cut) { Take $s $disk[$s] }
    if ($cut) { Fresh }
}
function Read-One($s) {
    $f = "$Out\reads\$s"; if (Test-Path $f) { Remove-Item $f -Recurse -Force }; New-Item -ItemType Directory $f | Out-Null
    Copy-Item "$Out\stage\$s.sha256" "$f\image.sha256"; $script:winbuild | Set-Content "$f\build.txt"; Send-File "$Out\stage\$s.vhdx" "C:/corpus/$s.vhdx"
    $cut = $design[$s].server.end -eq 'cut' -or $design[$s].after
    foreach ($m in 'ro', 'child') {
        $again = $false
        for ($try = 1; ; $try++) {
            try {
                $o = Invoke-Guest "list $s $m" -May -Limit 120 -With @{ s = $s; m = $m; keep = [int][bool]$cut; old = [int][bool]($design[$s].server.machine -and -not $design[$s].server.then) } {
                    $p = "C:\corpus\$s.vhdx"; $before = (Get-FileHash $p).Hash; $a = $p; if ($m -eq 'ro') { $n = [int](Invoke-Checked $ref attach $p ro) } else { $a = "C:\corpus\$s-w.vhdx"; Remove-Item $a -ErrorAction SilentlyContinue; Invoke-Checked $ref child $a $p; $n = [int](Invoke-Checked $ref attach $a) }
                    try {
                        $v = Open-Volume $n -Write:($m -eq 'child'); "read-only: $((Get-Disk $n).IsReadOnly)"; $root = $v
                        if ($old) { mountvol T: (Get-Partition $n | ForEach-Object AccessPaths | Where-Object { $_ -match 'Volume\{' } | Select-Object -First 1); Start-Sleep 2; $root = '\\.\T:' }       # a volume of an older version is not recognized through its device name; T: alone opens a folder, and the questions about the volume are refused
                        Invoke-Native C:\corpus\refsref.exe list "$root\" $s "C:\corpus\$s-$m.jsonl"; $code = $LASTEXITCODE; if ($old) { mountvol T: /D }
                        if ($m -eq 'child' -and -not $code) { $null = Invoke-Native $ref close $v; if ($keep) { Copy-Disk $n "C:\corpus\$s-after.disk" } }
                    } catch { $code = 9; "$_" } finally { Invoke-Checked $ref detach $a }
                    if ((Get-FileHash $p).Hash -ne $before) { throw 'the image changed' }; "code $code"
                }
                $o | Where-Object { $_ -notmatch '^code|^read-only' } | Out-Log
                if ($o -contains 'code 0') { Receive-File "C:/corpus/$s-$m.jsonl" "$f\view-$m.jsonl"; if ($m -eq 'child' -and $cut) { $i = Receive-Volume "$s-after" $(if ($design[$s].server.sector) { $design[$s].server.sector } else { 512 }); $null = Invoke-Vhdx copy $i "$f\after.img"; Remove-Item $i } }
                elseif ($o -match '^code ') {       # after one volume that it refused the system refuses the sound ones too, until it is started again: only the answer of a fresh machine counts
                    Fresh; if (-not $again) { $again = $true; Send-File "$Out\stage\$s.vhdx" "C:/corpus/$s.vhdx"; continue }; $o | Set-Content "$f\refused-$m.txt"; Send-File "$Out\stage\$s.vhdx" "C:/corpus/$s.vhdx"; break
                } else { throw "no answer: $($o -join ' ')" }
                break
            } catch { Say "  try $try`: $_"; Add-Content "$f\tries-$m.txt" "try $try`: $_"; Fresh; Send-File "$Out\stage\$s.vhdx" "C:/corpus/$s.vhdx"; if ($try -eq 2) { "hang or crash: $_" | Set-Content "$f\refused-$m.txt"; break } }
        }
    }
    $null = Invoke-Guest "drop $s" -With @{ s = $s } { Remove-Item "C:\corpus\$s*" -Force }
}
try {
    Invoke-Job refs-p2 {
        Send-File $program 'C:/corpus/'; $script:winbuild = Invoke-Guest 'build of the server' { $k = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "$($k.CurrentBuild).$($k.UBR)" }
        if ($Build) { Build-All }
        foreach ($s in $Read) { Read-One $s }
    }
} finally { Remove-Item -LiteralPath "$lock\owner", $lock -Recurse -Force }
