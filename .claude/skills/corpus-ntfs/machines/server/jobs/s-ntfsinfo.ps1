<# What Windows says of a stored NTFS image: fsutil fsinfo ntfsinfo, on a copy attached read-only.
     jobs/s-ntfsinfo.ps1 -Image FILE [-Sector 512|4096]
   Prints the lines. Exit code 1 when fsutil did not run. #>
param([Parameter(Mandatory)][string]$Image, [int]$Sector = 512)
. "$PSScriptRoot\..\lab.ps1"
$Image = (Resolve-Path $Image).Path
Invoke-Job ntfsinfo {
    Copy-Item $Image "$script:Run\info.img"
    $null = Read-Image "$script:Run\info.img" info ro $Sector
    $o = Invoke-Guest 'ntfsinfo' -With @{ f = 'C:\corpus\info-ro.vhdx' } {
        $k = [int](Invoke-Checked $ref attach $f ro)
        try { $null = Open-Volume $k 'V'; Invoke-Native fsutil fsinfo ntfsinfo V:; "fsutil exit code $LASTEXITCODE" } finally { Invoke-Checked $ref detach $f }
    }
    $o | ForEach-Object { Say "  $_" }
    if (($o -join "`n") -notmatch 'fsutil exit code 0') { throw 'fsutil did not run' }
}
