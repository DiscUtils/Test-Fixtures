<# S2 and S4, as far as they go without NT 4.0: what format.com writes before the driver has mounted the volume, and what a mount makes of it. #>
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job s-fresh {
    $d = New-TargetDisk fresh 24MB; $lun = Connect-Disk $d; $null = Invoke-Guest 'format fresh' -With @{ lun = $lun } { New-Volume2 $lun fresh '/Q' }; Stop-Hard; Disconnect-Disk $d
    $i = Get-VolumeImage $d fresh; Show-Raw $i; Start-Machine; $j = "$script:Run\noflag.img"; & $Python -I "$PSScriptRoot\..\rawdiff.py" edit $i $j no-upgrade-flag | ForEach-Object { Say "  $_" }
    foreach ($x in @($i, 'fresh'), @($j, 'noflag')) {
        $null = Read-Image $x[0] $x[1] ro -May; $v = Read-Image $x[0] $x[1] child -May; if ($v) { (Get-Content $v -TotalCount 1) -match '"ntfs:version":"[^"]*"' | Out-Null; Say "  listed as $($Matches[0])" }
        $a = Receive-Volume "$($x[1])-after"; Show-Raw $a '^(version|[0-9]+ )'
    }
}
