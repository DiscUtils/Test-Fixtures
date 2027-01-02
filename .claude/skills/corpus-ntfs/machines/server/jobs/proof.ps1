<# The proof of the reference: small volumes of the main forms, written by the server, listed by it read-only, and compared with the job
   and with four programs that are not Windows, one of them ours (outside.sh). -Only NAME,...: these volumes alone. #>
param([string[]]$Only)
. "$PSScriptRoot\..\lab.ps1"
$volumes = @(
    # name, bytes of the disk, sector, options of format, what runs before the steps, what runs after them, what it adds to the expectation
    @('p-resident', 8MB, 512, '/Q'), @('p-fragmented', 8MB, 512, '/Q'), @('p-sparse', 8MB, 512, '/Q'), @('p-lznt1', 8MB, 512, '/Q'), @('p-streams', 8MB, 512, '/Q'), @('p-links', 8MB, 512, '/Q /A:1024'),
    @('p-large', 12MB, 512, '/Q'), @('p-attrlist', 12MB, 512, '/Q /A:512'), @('p-meta', 8MB, 512, '/Q'), @('p-4kn', 16MB, 4096, '/Q'),
    @('p-reparse', 8MB, 512, '/Q', {}, {
        cmd /c 'mklink T:\file-link.txt plain.txt & mklink /D T:\folder-link target & mklink T:\absolute.txt C:\nowhere\x.txt & mklink T:\dangling.txt "no such file" & mklink /J T:\junction-2 C:\' | Out-Null
        # a tag of nobody, with a GUID, as any program may set it
        'unknown' | Set-Content T:\unknown-tag.txt -NoNewline; Invoke-Checked $ref reparse T:\unknown-tag.txt '00000abc' '11223344556677889900aabbccddeeff' '0102030405060708'
    }, @{ '/file-link.txt' = @{ type = 'symlink'; target = 'plain.txt' }; '/folder-link' = @{ type = 'symlink'; target = 'target' }; '/absolute.txt' = @{ type = 'symlink'; target = '\??\C:\nowhere\x.txt' }; '/junction-2' = @{ type = 'dir'; target = '\??\C:\' }; '/dangling.txt' = @{ type = 'symlink'; target = 'no such file' }
          '/unknown-tag.txt' = @{ type = 'file'; size = 7; tag = 'unknown_0x00000abc' } }),
    @('p-names', 8MB, 512, '/Q /S:enable', { mkdir T:\cased | Out-Null; Invoke-Checked fsutil file setCaseSensitiveInfo T:\cased enable }, {}, @{ '/cased' = @{ type = 'dir' } })
)
Invoke-Job proof {
    $bad = @()
    foreach ($v in $volumes | Where-Object { -not $Only -or $_[0] -in $Only }) {
        $n, $bytes, $sector, $opt, $before, $after, $also = $v; Say "---- $n"
        $d = New-TargetDisk $n $bytes $sector; $lun = Connect-Disk $d
        $null = Invoke-Guest "format $n" -With @{ lun = $lun; n = $n; opt = $opt } ([scriptblock]::Create("New-Volume2 `$lun `$n `$opt.Split(' ')`n$before"))
        Invoke-Steps "$PSScriptRoot\proof\$n.job" $lun
        $null = Invoke-Guest "close $n" -With @{ lun = $lun } ([scriptblock]::Create("$after`nClose-Volume T `$lun")); Disconnect-Disk $d
        $i = Get-VolumeImage $d $n; Show-Raw $i '^log'; $r = Read-Image $i $n ro $sector -Again
        if ($also) { $also | ConvertTo-Json -Depth 5 | Set-Content "$script:Run\$n.also.json" }
        try { Compare-View $i $r $sector -Job $n } catch { $bad += $n }
    }
    if ($bad) { throw "differences on: $bad" }
}
