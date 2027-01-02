<# machine.ps1 -Phase make|read -Work FOLDER: one session of corpus-server2025. make: the disks of bases.py and the held ones (power cut), as made.pkg and
   held.pkg. read: the disks of read.pkg by plan.jsonl, answers in answers.jsonl. Takes and gives back the lock of the machine; leaves it off at its clean
   checkpoint. Nothing is attached to this computer. -Tag NAME: a few disks for a set that is there: make takes only those of -Only and writes made.NAME.pkg; read takes
   read.NAME.pkg and plan.NAME.jsonl and writes answers.NAME.jsonl. A parent on drive X: gets one, a disk file inside the machine. #>
param([Parameter(Mandatory)][ValidateSet('make', 'read')]$Phase, [Parameter(Mandatory)][string]$Work, [string[]]$Only, [string]$Tag, [string]$Lab = 'D:\DiscUtils-Test-Fixtures\worktrees\ntfs-catalog\.claude\skills\corpus-ntfs\machines\server\lab.ps1')
. $Lab
if ($Phase -eq 'make' -and [bool]$Tag -ne [bool]$Only) { throw '-Only and -Tag go together' }
$dot = $Tag ? ".$Tag" : ''; $steps = "$Work\make\steps.jsonl"
if ($Only -and $Phase -eq 'make') {
    $take = $false; $some = foreach ($l in [IO.File]::ReadAllLines($steps)) { if ($l.StartsWith('["dir"')) { $take = ($l | ConvertFrom-Json)[1] -in $Only }; if ($take) { $l } }
    $steps = "$Work\make\steps$dot.jsonl"; [IO.File]::WriteAllLines($steps, [string[]]$some)
}
$vmlock = "$Fixtures\staging-windows\vm.lock"
$null = New-Item -ItemType Directory $vmlock -ErrorAction Stop                      # fails when another has it
Set-Content "$vmlock\owner" "vhd + vhdx helper ($Phase), $(Get-Date -Format s), about $($Tag ? 5 : 30) minutes"
try {
    $lock = [IO.File]::Open("$Base\lock", 'Open', 'ReadWrite', 'None')
    try {
        $script:Run = "$Work\runs\$Phase-$(Get-Date -Format 'yyyyMMdd-HHmmss')"; $null = New-Item -ItemType Directory -Force $script:Run
        try {
            Restore-Machine $Ready; Start-Machine
            Send-File "$Work\publish\vhdlab.exe" 'C:/corpus/vhdlab.exe'
            if ($Phase -eq 'make') {
                Send-File "$Work\make\inner-1m.vhd" 'C:/corpus/inner-1m.vhd'; Send-File $steps 'C:/corpus/steps.jsonl'
                $names = $Tag ? @() : (Get-ChildItem "$Work\make\holds\*.jsonl").BaseName
                if (Select-String -Path $steps -Pattern '"X:' -SimpleMatch -Quiet) {
                    Invoke-Guest 'drive X' { Set-Content C:\corpus\x.txt 'create vdisk file=C:\corpus\x.vhdx maximum=512 type=expandable', 'attach vdisk', 'online disk noerr', 'attributes disk clear readonly', 'create partition primary', 'assign letter=X'
                        diskpart /s C:\corpus\x.txt | Where-Object { $_ -match '\w' -and $_ -notmatch 'percent' }; cmd /c 'format X: /FS:NTFS /Q /Y 2>&1' | Where-Object { $_ -match '\w' }; if (-not (Test-Path X:\)) { throw 'no drive X' } } | ForEach-Object { Say "  $_" } }
                Invoke-Guest 'make' -Limit 2400 -With @{ names = ($names -join ' ') } { $null = mkdir C:\corpus\d, C:\corpus\h; $k = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "$($k.CurrentBuildNumber).$($k.UBR) vhdmp $((Get-Item C:\Windows\System32\drivers\vhdmp.sys).VersionInfo.ProductVersion)"
                    Set-Location C:\corpus\d; C:\corpus\vhdlab.exe make C:\corpus\steps.jsonl
                    foreach ($n in $names -split ' ' -ne '') { Move-Item C:\corpus\d\$n C:\corpus\h }
                    C:\corpus\vhdlab.exe pack C:\corpus\made.pkg C:\corpus\d; "$((Get-Item C:\corpus\made.pkg).Length) bytes"; Write-VolumeCache C } | ForEach-Object { Say "  $_" }
                Receive-File 'C:/corpus/made.pkg' "$Work\made$dot.pkg"
                if (-not $Tag) {
                Get-ChildItem "$Work\make\holds\*.jsonl" | ForEach-Object { Send-File $_.FullName "C:/corpus/h/$($_.Name)" }
                $p = Invoke-Guest 'hold' -NoWait -With @{ names = ($names -join ' ') } {
                    $all = foreach ($n in $names -split ' ') { Start-Process C:\corpus\vhdlab.exe -ArgumentList 'hold', "C:\corpus\h\$n\disk.vhdx", "C:\corpus\h\$n.jsonl" -NoNewWindow -PassThru }
                    $all | Wait-Process }
                $until = (Get-Date).AddSeconds(240); $out = Get-ChildItem "$script:Run\*-hold.out"
                while (@(Select-String -Path $out -Pattern '^(held|ERROR)').Count -lt $names.Count -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 100 }
                Stop-Hard; Get-Content $out | ForEach-Object { Say "  $_" }; try { $p.Kill() } catch {}
                Start-Machine
                Invoke-Guest 'pack held' -Limit 300 { C:\corpus\vhdlab.exe pack C:\corpus\held.pkg C:\corpus\h; "$((Get-Item C:\corpus\held.pkg).Length) bytes" } | ForEach-Object { Say "  $_" }
                Receive-File 'C:/corpus/held.pkg' "$Work\held.pkg" }
            } else {
                Send-File "$Work\read$dot.pkg" 'C:/corpus/read.pkg'; Send-File "$Work\plan$dot.jsonl" 'C:/corpus/plan.jsonl'
                Invoke-Guest 'read' -Limit 3400 {
                    $k = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "$($k.CurrentBuildNumber).$($k.UBR) vhdmp $((Get-Item C:\Windows\System32\drivers\vhdmp.sys).VersionInfo.ProductVersion)"
                    $x = 'C:\corpus\vhdlab.exe'; $null = mkdir C:\corpus\r; & $x unpack C:\corpus\read.pkg C:\corpus\r
                    foreach ($l in [IO.File]::ReadAllLines('C:\corpus\plan.jsonl', [Text.UTF8Encoding]::new($false))) {
                        $e = $l | ConvertFrom-Json; [IO.File]::WriteAllText('C:\corpus\ranges.txt', $e.ranges)
                        $r = [ordered]@{ id = $e.id }
                        foreach ($m in $e.modes) {
                            $since = Get-Date
                            $p = Start-Process $x -ArgumentList 'read', "`"C:\corpus\r\$($e.file)`"", 'C:\corpus\ranges.txt', $m -NoNewWindow -PassThru -RedirectStandardOutput C:\corpus\one.out -RedirectStandardError C:\corpus\one.err
                            $null = $p.Handle; if (-not $p.WaitForExit(180000)) { $p.Kill(); $r[$m] = 'timeout'; continue }
                            $p.WaitForExit(); $t = [IO.File]::ReadAllText('C:\corpus\one.out').Trim(); $r[$m] = try { $t | ConvertFrom-Json } catch { "exit $($p.ExitCode): $t" }
                            $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-VHDMP-Operational'; StartTime = $since } -ErrorAction SilentlyContinue | Where-Object LevelDisplayName -ne 'Information' | ForEach-Object { "$($_.Id): $("$($_.Message)" -replace '\s+', ' ')" } | Select-Object -Unique -First 4)
                            if ($ev.Count) { $r["events_$m"] = $ev }
                        }
                        [IO.File]::AppendAllText('C:\corpus\answers.jsonl', "$($r | ConvertTo-Json -Depth 9 -Compress)`n", [Text.UTF8Encoding]::new($false))
                    } } | ForEach-Object { Say "  $_" }
                Receive-File 'C:/corpus/answers.jsonl' "$Work\answers$dot.jsonl"
            }
        } finally { Restore-Machine $Clean }
    } finally { $lock.Dispose() }
} finally { Remove-Item "$vmlock\owner"; Remove-Item $vmlock }
