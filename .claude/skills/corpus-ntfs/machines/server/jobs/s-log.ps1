<# Settles S7, S9, S13: a volume cut off with work in the log, in both versions of the log; what a read-only and a writable attachment do
   with unclean, relabelled and damaged volumes; and what a writable mount adds to a clean one. Also proves the time limit. #>
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job s-log {
    # S7
    foreach ($n in 'log2', 'log1') {
        if ($n -eq 'log1') { Invoke-Guest 'NtfsDisableLfsUpgrade = 1' { Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem NtfsDisableLfsUpgrade 1 -Type DWord }; Stop-Machine; Start-Machine }
        $d = New-TargetDisk $n 24MB; $lun = Connect-Disk $d
        $null = Invoke-Guest "format $n" -With @{ lun = $lun; n = $n } { New-Volume2 $lun $n '/Q' }
        Invoke-Steps "$PSScriptRoot\s-log-base.job" $lun; $null = Invoke-Guest 'close and open' -With @{ lun = $lun } { Close-Volume T $lun; $null = Open-Volume (Get-Lun $lun).Number T -Write }
        Invoke-Steps "$PSScriptRoot\s-log-work.job" $lun; Stop-Hard; Disconnect-Disk $d
        $i = Get-VolumeImage $d $n; Show-Raw $i
        if ($n -eq 'log1') { Restore-Machine }; Start-Machine
        $null = Read-Image $i $n ro -May
        $v = Read-Image $i $n child -May; if ($v) { Compare-View $i $v -Job s-log-base, s-log-work -Readers '' -May }
        Show-Raw (Receive-Volume "$n-after")
    }
    # what format.com leaves before anything mounted the volume: the disk is taken away at once
    $d = New-TargetDisk fresh 24MB; $lun = Connect-Disk $d; $null = Invoke-Guest 'format fresh' -With @{ lun = $lun } { New-Volume2 $lun fresh '/Q' }; Stop-Hard; Disconnect-Disk $d
    Show-Raw (Get-VolumeImage $d fresh) '.'; Start-Machine
    # S13: the clean twin, before and after a writable mount
    $d = New-TargetDisk clean 24MB; $lun = Connect-Disk $d
    $null = Invoke-Guest 'format clean' -With @{ lun = $lun } { New-Volume2 $lun clean '/Q' }; Invoke-Steps "$PSScriptRoot\s-log-base.job" $lun; Invoke-Steps "$PSScriptRoot\s-log-work.job" $lun
    $null = Invoke-Guest close -With @{ lun = $lun } { Close-Volume T $lun }; Disconnect-Disk $d; $c = Get-VolumeImage $d clean; Show-Raw $c
    $v = Read-Image $c clean child; Compare-View $c $v -Job s-log-base, s-log-work -May; $a = Receive-Volume clean-after; Show-Raw $a; & $Python -I "$PSScriptRoot\..\rawdiff.py" $c $a | ForEach-Object { Say "  $_" }
    # S5, S9: edits of the clean volume: another version number, and damage
    foreach ($e in 'version-3.0', 'version-1.2', 'index-block', 'record', 'boot') {
        $i = "$script:Run\$e.img"; & $Python -I "$PSScriptRoot\..\rawdiff.py" edit $c $i $e | ForEach-Object { Say "  $_" }
        foreach ($m in 'ro', 'child') {
            $v = Read-Image $i $e $m -May; if ($v) { & $Python -I "$PSScriptRoot\..\compare.py" check $v --job "$script:Run\s-log-base.job" "$script:Run\s-log-base.log" --job "$script:Run\s-log-work.job" "$script:Run\s-log-work.log" | Select-Object -First 8 -Last 1 | ForEach-Object { Say "  $_" }; Get-Content $v -TotalCount 1 | ForEach-Object { if ($_ -match '"ntfs:version":"[^"]*"') { Say "  $($Matches[0])" } } }
        }
        try { $a = Receive-Volume "$e-after"; Show-Raw $a '^version'; & $Python -I "$PSScriptRoot\..\rawdiff.py" $i $a | ForEach-Object { Say "  $_" } } catch { Say "  no volume afterwards: $_" }
    }
    # the time limit: this step has to end in a picture and a cut
    try { Invoke-Guest 'hang on purpose' -Limit 6 { Start-Sleep 60 }; throw 'the limit did not work' } catch { if ("$_" -notmatch 'passed its limit') { throw }; Say 'the time limit works' }
}
