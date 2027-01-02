# The last changes are forced to the log one by one and the machine stops at once: the log's last page is not full, so it stands only in a tail copy page.
$d = $P + 'cases\NTFS-VAL-LOG-009\'; [F]::Folder($d); foreach ($k in 0..31) { [F]::Text($d + "old$k.txt", "file $k") }; [F]::FlushVolume(); [F]::Remount()
foreach ($k in 0..31) { $null = [F]::Id($d + "old$k.txt") }
$name = { param($t) $x = [Text.Encoding]::Unicode.GetBytes($t); [byte[]]([byte[]]::new(16) + [BitConverter]::GetBytes([int]$x.Length) + $x + (0, 0)) }
foreach ($k in 0..31) { $h = [F]::Open($d + "old$k.txt", 0x10000, 3, 0x80000000L); [F]::SetInfo($h, 3, (& $name "$($d)new$k.txt")); $h.Dispose() }
Set-Content C:\corpus\ready READY; Start-Sleep 600
