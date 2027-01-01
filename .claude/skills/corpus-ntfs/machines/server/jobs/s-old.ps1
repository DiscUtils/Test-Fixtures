<# S4 and S5 with real volumes: what the server shows of a volume that an old Windows wrote, what a mount and chkdsk make of it, and whether the files are the job's.
   -Runs: folders of finished runs of host/machine.py, copied to this PC (<job>.img, texts\log.txt), and with a job that has a base also that base's. #>
param([Parameter(Mandatory)][string[]]$Runs, [string[]]$Only)
. "$PSScriptRoot\..\lab.ps1"
function Out { process { Say "  $_" } }
Invoke-Job s-old {
    $bad = @(); $base = @{}
    foreach ($r in $Runs) {
        $n = (Get-Content "$r\result.json" -Raw | ConvertFrom-Json).job; $base[$n] = "$(Get-Content "$PSScriptRoot\..\..\jobs\$n.job" | Where-Object { $_ -match '^base ' })" -replace '^base '
        Copy-Item "$PSScriptRoot\..\..\jobs\$n.job" $script:Run; Copy-Item "$r\texts\log.txt" "$script:Run\$n.log"; Copy-Item "$r\$n.img" $script:Run
    }
    foreach ($r in $Runs) {
        $n = (Get-Content "$r\result.json" -Raw | ConvertFrom-Json).job; $i = "$script:Run\$n.img"; $steps = @($base[$n], $n | Where-Object { $_ })
        if ($Only -and $n -notin $Only) { continue }
        $h = (Get-FileHash $i).Hash.ToLower(); $script:Facts["image $n"] = $h; if ($h -ne (Get-Content "$r\result.json" -Raw | ConvertFrom-Json).sha256) { throw "$n is not the image of the run" }
        Say "---- $n $h"; Show-Raw $i
        $clean = (Get-Content "$i.raw.txt") -match '^log.*(?<!NOT) clean$'; $old = (Get-Content "$i.raw.txt") -match '^version 1\.2'
        foreach ($m in 'ro', 'child') {
            $v = Read-Image $i $n $m -May; if (-not $v) { Say "  $m`: no listing"; if ($m -eq 'child' -or -not $old) { $bad += "$n-$m" }; continue }
            if ((Get-Content $v -TotalCount 1) -match '"ntfs:version":"[^"]*"') { Say "  $m $($Matches[0])" }
            # outside readers only where the volume is as it was written: a clean log, and no upgrade by the mount
            try { Compare-View $i $v -Job $steps -Readers $(if ($clean -and $m -eq 'ro') { 'records sleuthkit libfsntfs ntfs3' } else { '' }) } catch { $bad += "$n-$m"; Say "  $_" }
        }
        try { $a = Receive-Volume "$n-after"; Show-Raw $a; & $Python -I "$PSScriptRoot\..\rawdiff.py" $i $a | Select-Object -First 40 | Out } catch { Say "  no volume afterwards: $_" }
        # the volume as the mount left it: a 1.2 volume that the server upgraded, with its old files in the old form. Everybody can read that one
        if ($old -and $clean) { $v = Read-Image $a "$n-upgraded" ro -May; if ($v) { try { Compare-View $a $v -Job $steps } catch { $bad += "$n-upgraded"; Say "  $_" } } else { $bad += "$n-upgraded" } }
        # chkdsk: without /f read-only where the server takes the volume so, then on two children, the second with /f
        Invoke-Guest "chkdsk $n" -May -Limit 300 -With @{ n = $n } {
            function Check($what, $file, [switch]$Write, [string[]]$opt) {
                $k = [int](Invoke-Checked $ref attach $file $(if (-not $Write) { 'ro' }))
                try {
                    $null = Open-Volume $k 'V' -Write:$Write; "$what`:"; Invoke-Native chkdsk V: @opt | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent|Progress|Stage: +\d' } | ForEach-Object { "    $_" }; "$what exit code $LASTEXITCODE"
                    if ($Write) { Invoke-Native $ref close '\\.\V:'; Copy-Disk $k "C:\corpus\$n-chkdsk.disk" }
                } catch { "$what`: $_" } finally { Invoke-Checked $ref detach $file }
            }
            Check 'read-only' "C:\corpus\$n-child.vhdx"
            foreach ($o in @(), @('/f')) { $c = "C:\corpus\$n-c$($o.Count).vhdx"; Invoke-Checked $ref child $c "C:\corpus\$n-child.vhdx"; Check "child $o" $c -Write -opt $o }
        } | Out
        try { Show-Raw (Receive-Volume "$n-chkdsk") } catch { Say "  no volume after chkdsk: $_" }
    }
    if ($bad) { throw "differences or no listing: $bad" }
}
