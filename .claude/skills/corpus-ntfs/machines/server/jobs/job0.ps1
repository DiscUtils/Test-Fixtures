<# Job 0: a trivial volume through the whole chain, both ways: written by the server and read by the others, and written by mkntfs and
   read by the server. Nothing else runs before it passes. #>
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job job0 {
    $d = New-TargetDisk job0 16MB; $lun = Connect-Disk $d
    Invoke-Guest 'format' -With @{ lun = $lun } { New-Volume2 $lun JOB0 '/Q' } | ForEach-Object { Say "  $_" }
    Invoke-Steps "$PSScriptRoot\server-job0.job" $lun
    Invoke-Guest 'close' -With @{ lun = $lun } { Close-Volume T $lun } | Out-Null
    Disconnect-Disk $d
    $i = Get-VolumeImage $d job0
    foreach ($m in 'ro', 'child') { $v = Read-Image $i job0 $m; Compare-View $i $v -Job server-job0 }

    # the other way: a volume that Linux tools made
    $w = '/mnt/' + $script:Run.Substring(0, 1).ToLower() + $script:Run.Substring(2).Replace('\', '/')
    "set -e; cd '$w'; B=`$(ls -d /home/*/ntfs-lab/readers | head -1); truncate -s 8M foreign.img; `$B/sbin/mkntfs -q -F -Q -L FOREIGN -s 512 -c 4096 -p 2048 -H 255 -S 63 foreign.img; printf 'made by Linux\n' > hello.txt; `$B/sbin/ntfscp -f foreign.img hello.txt hello.txt" | Set-Content "$script:Run\foreign.sh" -NoNewline
    if ((Invoke-Program wsl.exe @('-d', 'Ubuntu', '-u', 'root', '--', 'bash', "$w/foreign.sh") 60 "$script:Run\foreign.txt") -ne 0) { throw "mkntfs: $(Get-Content "$script:Run\foreign.txt.err" -Raw)" }
    # its log was never closed by Windows (all FF), so the server refuses it read-only and takes it with a writable child
    if (Read-Image "$script:Run\foreign.img" foreign -May) { throw 'the server lists a volume without a closed log read-only' }
    $v = Read-Image "$script:Run\foreign.img" foreign child; Compare-View "$script:Run\foreign.img" $v
}
