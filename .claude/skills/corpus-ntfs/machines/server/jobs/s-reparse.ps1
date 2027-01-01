<# Settles S15 of the scope report, on volumes inside the machine. No old Windows is needed. #>
. "$PSScriptRoot\..\lab.ps1"
function Out { process { Say "  $_" } }
Invoke-Job s-reparse {
    # S15: WOF, and deduplication
    Invoke-Guest 'S15 WOF' -May -Limit 200 {
        $o = New-Scratch wof 48MB 512 wof '/Q'; Invoke-Native fltmc instances -v S: | Where-Object { $_ -match '\S' }; Invoke-Native fltmc attach wof S:; "attach exit $LASTEXITCODE"; $t = [Text.Encoding]::ASCII.GetBytes((1..9000 | ForEach-Object { "line $_ of a text" }) -join "`n")
        foreach ($a in 'xpress4k', 'xpress8k', 'xpress16k', 'lzx') { [IO.File]::WriteAllBytes("S:\$a.txt", $t); $null = Invoke-Native compact /C /EXE:$a "S:\$a.txt"; "compact $a exit $LASTEXITCODE" }
        Invoke-Checked $ref list '\\.\S:\' wof C:\corpus\wof.jsonl; Save-Scratch wof
    } | Out
    Receive-File 'C:/corpus/wof.jsonl' "$script:Run\wof.view.jsonl"; $null = Receive-Volume wof
    Invoke-Guest 'S15 dedup' -May -Limit 400 {
        # its job reads a snapshot, and the machine has the snapshot services off
        foreach ($s in 'VSS', 'swprv') { Set-Service $s -StartupType Manual }
        $o = New-Scratch dd 2GB 512 dd '/Q'; "format exit $made"; $r = [Random]::new(5); $b = New-Object byte[] 400000; $r.NextBytes($b); 1..3 | ForEach-Object { [IO.File]::WriteAllBytes("S:\same$_.bin", $b) }
        Enable-DedupVolume S: | Out-Null; Set-DedupVolume S: -MinimumFileAgeDays 0 -MinimumFileSize 32768; Start-DedupJob S: -Type Optimization -Wait | ForEach-Object { "job $($_.State)" }
        Get-WinEvent -LogName 'Microsoft-Windows-Deduplication/Operational' -MaxEvents 6 | ForEach-Object { "$($_.Id) $(($_.Message -split "`n")[0])" }
        Get-DedupStatus S: | ForEach-Object { "optimized $($_.OptimizedFilesCount) in policy $($_.InPolicyFilesCount)" }
        Invoke-Checked $ref list '\\.\S:\' dd C:\corpus\dd.jsonl; "written: $((Get-FileHash -InputStream ([IO.MemoryStream]::new($b))).Hash.ToLower())"; Save-Scratch dd
    } | Out
    Receive-File 'C:/corpus/dd.jsonl' "$script:Run\dd.view.jsonl"; Compare-View (Receive-Volume dd) "$script:Run\dd.view.jsonl" -Readers 'records sleuthkit libfsntfs' -May
    Get-Content "$script:Run\dd.view.jsonl" | Where-Object { $_ -match '^{"path":"/same' } | ForEach-Object { $e = $_ | ConvertFrom-Json; "$($e.path) through the reparse point: $($e.'ntfs:content_through_reparse'.content.sha256)" } | Out
}
