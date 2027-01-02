<# Settles S1: does anything write to a volume that nobody uses? Two copies of one volume are mounted writably, one after the other; one is
   closed at once, the other after -Minutes. What only the second one has is the machine's doing. #>
param([int]$Minutes = 10)
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job s-idle {
    $d = New-TargetDisk base 24MB; $lun = Connect-Disk $d
    $null = Invoke-Guest format -With @{ lun = $lun } { New-Volume2 $lun base '/Q' }; Invoke-Steps "$PSScriptRoot\proof\p-links.job" $lun
    $null = Invoke-Guest close -With @{ lun = $lun } { Close-Volume T $lun }; Disconnect-Disk $d; $i = Get-VolumeImage $d base
    $x = "$script:Run\base-x.vhdx"; $null = Invoke-Vhdx wrap $i $x 512; Send-File $x C:/corpus/quick.vhdx; Send-File $x C:/corpus/idle.vhdx; Remove-Item $x
    Invoke-Guest "idle for $Minutes minutes" -With @{ m = $Minutes } -Limit ($Minutes * 60 + 120) {
        # one after the other: they are copies with one disk signature, and Windows leaves the second such disk offline
        function Mount-Copy($k, $l) { $n = [int](Invoke-Checked $ref attach "C:\corpus\$k.vhdx"); $null = Open-Volume $n $l -Write; if (-not (Invoke-Native cmd /c "dir ${l}:\ /a /b")) { throw "$k is not mounted" }; $n }
        $n = Mount-Copy quick Q; Invoke-Checked $ref close '\\.\Q:'; Copy-Disk $n C:\corpus\quick.disk; Invoke-Checked $ref detach C:\corpus\quick.vhdx
        $n = Mount-Copy idle R
        Start-Sleep ($m * 60); Invoke-Native cmd /c 'dir R:\ /a /s /b' 
        Invoke-Checked $ref close '\\.\R:'; Copy-Disk $n C:\corpus\idle.disk
        Get-Service WSearch, SysMain, VSS, defragsvc, swprv, srmsvc -ErrorAction SilentlyContinue | ForEach-Object { "$($_.Name) $($_.Status) $($_.StartType)" }
    } | ForEach-Object { Say "  $_" }
    $q = Receive-Volume quick; $r = Receive-Volume idle
    foreach ($p in @($i, $q), @($q, $r)) { Say "from $(Split-Path $p[0] -Leaf) to $(Split-Path $p[1] -Leaf)"; & $Python -I "$PSScriptRoot\..\rawdiff.py" $p[0] $p[1] | ForEach-Object { Say "  $_" } }
}
