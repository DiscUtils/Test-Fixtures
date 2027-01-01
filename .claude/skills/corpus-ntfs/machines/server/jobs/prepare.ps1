<# Makes the checkpoint "jobs-ready" from the clean one: the tools are in C:\corpus, the machine is running, no target is attached.
   Run it again after a change to ntfsref.exe, job.exe or guest.ps1; the old "jobs-ready" is replaced, the clean checkpoint stays. #>
. "$PSScriptRoot\..\lab.ps1"
$old = Get-VMSnapshot -VMName $Vm -Name $Ready -ErrorAction SilentlyContinue
Invoke-Job prepare -From $Clean {
    foreach ($f in "$Tool\ntfsref.exe", "$Tool\job.exe", "$PSScriptRoot\..\guest.ps1") { Send-File $f 'C:/corpus/' }
    Invoke-Guest 'what is there' -Limit 300 {
        $v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
        "build $($v.CurrentBuild).$($v.UBR) $($v.EditionID) $($v.InstallationType)"
        "ntfs.sys $((Get-Item C:\Windows\System32\drivers\ntfs.sys).VersionInfo.ProductVersion)"
        $null = Invoke-Native $ref; "ntfsref $LASTEXITCODE"; & C:\corpus\job.exe /version; "job.exe $LASTEXITCODE"
        foreach ($c in 'chkdsk.exe', 'format.com', 'convert.exe', 'compact.exe', 'cipher.exe', 'fsutil.exe', 'diskpart.exe') { "$c $([bool](Get-Command $c -ErrorAction SilentlyContinue))" }
        foreach ($c in 'Get-Disk', 'New-Partition', 'Enable-DedupVolume') { "$c $([bool](Get-Command $c -ErrorAction SilentlyContinue))" }
        foreach ($c in 'lastaccess', '8dot3') { fsutil behavior query "disable$c" }; fsutil behavior query bugcheckoncorrupt
        'automount', 'san' | Set-Content C:\corpus\dp.txt -Encoding ascii; diskpart /s C:\corpus\dp.txt | Where-Object { $_ -match 'mount|SAN' }
        Get-Disk | Sort-Object Number | ForEach-Object { "disk $($_.Number) $($_.Location) $($_.OperationalStatus) $($_.PartitionStyle)" }
        Get-Service WSearch, VSS, TrkWks, defragsvc, wuauserv, EFS -ErrorAction SilentlyContinue | ForEach-Object { "$($_.Name) $($_.Status) $($_.StartType)" }
    } | ForEach-Object { Say "  $_" }
    if ($old) { Get-VMSnapshot -VMName $Vm -Name $Ready | Remove-VMSnapshot; while ((Get-VM -Name $Vm).Status -match 'erg') { Start-Sleep 1 } }
    Checkpoint-VM -Name $Vm -SnapshotName $Ready; Say 'checkpoint made'
}
