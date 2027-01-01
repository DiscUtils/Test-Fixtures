<# Why the server does not replay the log of an unclean NT 4.0 volume: the server's own unclean volume (run of s-log.ps1, log version 1.1), as it is and relabelled 1.2, and
   NT 4.0's (-Old: folder of a run of nt4-unclean), each under a writable child. #>
param([Parameter(Mandatory)][string]$Log, [Parameter(Mandatory)][string]$Old)
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job s-old-log {
    foreach ($j in 's-log-base', 's-log-work') { Copy-Item "$Log\$j.job", "$Log\$j.log" $script:Run }
    Copy-Item "$PSScriptRoot\..\..\jobs\nt4-unclean.job" $script:Run; Copy-Item "$Old\texts\log.txt" "$script:Run\nt4-unclean.log"; Copy-Item "$Old\nt4-unclean.img", "$Log\log1.img" $script:Run
    & $Python -I "$PSScriptRoot\..\rawdiff.py" edit "$script:Run\log1.img" "$script:Run\log1-as-1.2.img" version-1.2 | ForEach-Object { Say "  $_" }
    foreach ($n in 'log1', 'log1-as-1.2', 'nt4-unclean') {
        Say "---- $n"; $i = "$script:Run\$n.img"; Show-Raw $i; $v = Read-Image $i $n child -May
        if ($v) { if ((Get-Content $v -TotalCount 1) -match '"ntfs:version":"[^"]*"') { Say "  $($Matches[0])" }; Compare-View $i $v -Job $(if ($n -match '^log1') { 's-log-base', 's-log-work' } else { 'nt4-unclean' }) -Readers '' -May }
    }
}
