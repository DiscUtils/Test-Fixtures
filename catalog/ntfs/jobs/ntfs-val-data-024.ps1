$C = $P + 'cases\'
# a sparse file whose last clusters have numbers just below 2 to the power of 32
$d = $C + 'NTFS-VAL-DATA-024\'; [F]::Folder($d); $h = [F]::Open($d + 'subject', 0xC0000000, 1, 0); [F]::Sparse($h); [F]::WriteAt($h, 0, [F]::Lines('the first clusters of the file', 8192, 0))
foreach ($less in 16, 128) { $end = (4294967296 - $less) * 512; try { [F]::End($h, $end); [F]::WriteAt($h, $end - 8192, [F]::Lines('the last clusters of the file', 8192, 0)); "size $end"; break } catch { "size $end`: $_" } }
[F]::Flush($h); $h.Dispose(); "runs $([F]::Runs($d + 'subject') | ForEach-Object { "[$_]" })"
