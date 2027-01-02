# deleted the POSIX way while another handle is open: the name goes at once, the file stays in $Extend\$Deleted until the handle is closed, which never happens
$d = $P + 'cases\NTFS-VAL-RECORD-016\'; [F]::Folder($d); [F]::Text($d + 'beside.txt', 'the file that stays')
[F]::Write($d + 'deleted.txt', [F]::Lines('/cases/NTFS-VAL-RECORD-016/deleted.txt', 5000, 0)); [F]::FlushVolume(); "record $([F]::Number($d + 'deleted.txt'))"
$global:held = [F]::Open($d + 'deleted.txt', 0x80000000, 3, 0); $h = [F]::Open($d + 'deleted.txt', 0x10000, 3, 0); [F]::PosixDelete($h); $h.Dispose(); "listed: $([IO.Directory]::GetFiles('T:\cases\NTFS-VAL-RECORD-016'))"
[F]::FlushVolume(); Set-Content C:\corpus\ready READY; Start-Sleep 600
