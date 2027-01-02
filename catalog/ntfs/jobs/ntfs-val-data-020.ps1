$C = $P + 'cases\'
# Clusters allocated behind the end of a file, with old bytes in them: a program had room reserved and was stopped by a power cut before it closed the file.
$d = $C + 'NTFS-VAL-DATA-020\'; [F]::Folder($d)
[F]::Write($d + 'before', [F]::Lines('old bytes that are in no file', 65536, 0)); [F]::FlushVolume(); "the old file: $([F]::Runs($d + 'before') | ForEach-Object { "[$_]" })"; [F]::Delete($d + 'before'); [F]::Remount()
$global:h = [F]::Open($d + 'subject', 0xC0000000, 1, 0); [F]::Allocate($h, 32768); [F]::WriteAt($h, 0, [F]::Lines('/cases/NTFS-VAL-DATA-020/subject', 5000, 0)); [F]::Flush($h); [F]::FlushVolume()
"subject: $([F]::Runs($d + 'subject') | ForEach-Object { "[$_]" })"
Set-Content C:\corpus\ready READY; Start-Sleep 600
