<# Settles S2, S11, S12 of the scope report, on volumes inside the machine. No old Windows is needed. #>
. "$PSScriptRoot\..\lab.ps1"
function Out { process { Say "  $_" } }
Invoke-Job s-format {
    # S2, S11, and one volume with 4096-byte sectors
    foreach ($c in @(@('a64k', 64MB, 512, '/Q /A:64K'), @('a2m', 1GB, 512, '/Q /A:2M'), @('l4k', 32MB, 512, '/Q /L'), @('s4k', 32MB, 4096, '/Q'), @('a512', 16MB, 512, '/Q /A:512'))) {
        $n, $size, $sector, $opt = $c
        Invoke-Guest "format $n" -May -With @{ n = $n; size = $size; sector = $sector; opt = $opt } { $o = New-Scratch $n $size $sector $n $opt -at $(if ($n -eq 'a2m') { 2MB } else { 1MB }); "format exit $made"; if ($made) { $o; Save-Scratch $n -Drop } else { 'x' * 9000 | Set-Content S:\x.txt; Save-Scratch $n } } | Out
        if ($n -ne 'a2m') { $i = Receive-Volume $n $sector; Show-Raw $i '^version' }
        else { Invoke-Guest 'boot sector a2m' -May { $b = New-Object byte[] 512; $f = [IO.File]::OpenRead('C:\corpus\a2m.disk'); $f.Position = 2MB; $null = $f.Read($b, 0, 512); $f.Dispose(); "boot 11..68: $(($b[11..68] | ForEach-Object { $_.ToString('x2') }) -join ' ')" } | Out }
    }
    # S12: which disk sizes format takes, and the size of the log
    Invoke-Guest 'S12 smallest' -Limit 500 {
        foreach ($k in 3584, 3712, 3840, 3968, 4096, 6144, 12288) {
            foreach ($opt in '/Q', '/Q /A:512') {
                $n = "z$k$($opt.Length)"; $o = New-Scratch $n (1MB + 1024 * $k) 512 z $opt
                $log = if ($made) { "refused: $($o | Select-Object -Last 1)" } else { (Invoke-Native chkdsk S: /L | Where-Object { $_ -match 'log|KB in use by the system' }) -join '; ' }
                "disk 1 MB + $k KB, $opt : exit $made $log"; Save-Scratch $n -Drop
            }
        }
        foreach ($opt in '/Q /LogSize:2048', '/Q /LogSize:512', '/Q /LogSize:256') { $o = New-Scratch "g$($opt.Length)$($opt[-1])" 17MB 512 g $opt; "format $opt : exit $made $(if ($made) { $o | Select-Object -Last 2 } else { (Invoke-Native chkdsk S: /L | Where-Object { $_ -match 'current log' }) })"; Save-Scratch "g$($opt.Length)$($opt[-1])" -Drop }
        foreach ($l in 512, 1024, 2048, 4096) { $o = New-Scratch "l$l" 17MB 512 l '/Q'; "chkdsk /L:$l : $((Invoke-Native chkdsk S: /L:$l /X | Where-Object { $_ -match 'log|size' }) -join '; ')"; Save-Scratch "l$l" -Drop }
    } | Out
}
