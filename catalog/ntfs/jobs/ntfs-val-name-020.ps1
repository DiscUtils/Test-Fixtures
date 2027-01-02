# a chain of folders with names of one letter, each in the one before, and a file in the last
$d = $P + 'cases\NTFS-VAL-NAME-020'; [F]::Folder($d); foreach ($k in 1..1900) { $d += '\' + [char](97 + $k % 26); [F]::Folder($d) }
[F]::Text($d + '\deep.txt', 'the file at the end of the chain'); "length of the path: $($d.Length + 9)"
