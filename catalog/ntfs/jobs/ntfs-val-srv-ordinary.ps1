$C = $P + 'cases\'
function Case($id) { [F]::Folder($C + $id); "$C$id\" }

# an empty file whose $DATA is resident with the value at the very end of the attribute
$d = Case 'NTFS-VAL-ATTR-009'; [F]::Write($d + 'empty', [byte[]]::new(0)); [F]::Text($d + 'beside.txt', 'a file beside the empty one')
# resident files: the allocated length is the length rounded up to 8
$d = Case 'NTFS-VAL-DATA-021'; [F]::Text($d + '13.txt', 'thirteen byte'); [F]::Write($d + '100.txt', [F]::Lines('/cases/NTFS-VAL-DATA-021/100.txt', 100, 0))
# streams as the property page of Windows 2000 and Office name them
$d = Case 'NTFS-VAL-DATA-025'; $e = [string][char]5; [F]::Text($d + 'subject.txt', 'a file with summary properties')
[F]::Write($d + 'subject.txt:' + $e + 'SummaryInformation', [F]::Lines('SummaryInformation', 320, 0))
[F]::Write($d + 'subject.txt:' + $e + 'DocumentSummaryInformation', [F]::Lines('DocumentSummaryInformation', 192, 0))
[F]::Write($d + 'subject.txt:{4c8cc155-6c1e-11d1-8e41-00c04fb9386d}', [byte[]]::new(0))
# a stream with a letter outside ASCII, opened in the other case
$d = Case 'NTFS-VAL-DATA-028'; [F]::Text($d + 'subject', 'the unnamed stream'); $low = 'caf' + [char]0xE9; $up = 'CAF' + [char]0xC9; [F]::Text($d + "subject:$low", 'the stream with a small e acute')
$r = [IO.StreamReader]::new([IO.FileStream]::new([F]::Open($d + "subject:$up", 0x80000000, 3, 0), 'Read')); 'stream opened in the other case: ' + $r.ReadToEnd(); $r.Dispose()
# names of 255 units made of surrogate pairs and one unit more, which differ in the last unit
$d = Case 'NTFS-VAL-NAME-019'; $face = [char]::ConvertFromUtf32(0x1F600) * 127; [F]::Text($d + $face + 'a', 'first of 255 units'); [F]::Text($d + $face + 'b', 'second of 255 units, longer')
# one file with four names, of which one has a short partner
$d = Case 'NTFS-VAL-NAME-021'; [F]::Folder($d + 'other'); [F]::Text($d + 'the long first name.txt', 'one file, four names'); [F]::Link($d + 'a second long name.txt', $d + 'the long first name.txt')
[F]::Link($d + 'other\a third long name.txt', $d + 'the long first name.txt'); [F]::Link($d + 'plain.txt', $d + 'the long first name.txt')
# the same letter composed and decomposed
$d = Case 'NTFS-VAL-NAME-022'; [F]::Text($d + 'caf' + [char]0xE9 + '.txt', 'composed: U+00E9'); [F]::Text($d + 'cafe' + [char]0x301 + '.txt', 'decomposed: U+0065 U+0301, longer')
# a hard link and a short name: the link count counts neither more nor less than the long names
$d = Case 'NTFS-VAL-RECORD-018'; [F]::Text($d + 'a file with a long name.txt', 'two names and a short one'); [F]::Link($d + 'second.txt', $d + 'a file with a long name.txt')
foreach ($id in 'NTFS-VAL-RECORD-015', 'NTFS-VAL-MFT-011', 'NTFS-VAL-MFT-012', 'NTFS-VAL-BOOT-011', 'NTFS-VAL-DATA-022') { $d = Case $id; [F]::Text($d + 'subject.txt', "read through the volume's ordinary structures: $id") }

# What the disks with a lost write are made of: the old sectors are printed here, then the operation is done whole.
[F]::Folder($P + 'lost'); $L = $P + 'lost\'
function Old($what, $at, $bytes) { "old $what at $at $([F]::Hex([F]::Raw($at, $bytes)))" }
function Reuse($folder, $number, $make) {   # new files until one takes the freed record
    foreach ($k in 0..400) { $n = "$folder\new$('{0:d3}' -f $k).txt"; & $make $n; if ([F]::Number($n) -eq $number) { return $n } }
    throw "record $number was not used again"
}
# a folder in index blocks, one name of it deleted and its record used by a file of another folder
foreach ($n in 'index', 'index2', 'list2') { [F]::Folder($L + $n) }; foreach ($k in 0..39) { [F]::Text($L + "index\name of a file $('{0:d3}' -f $k).txt", "index file $k") }
$victim = $L + 'index\name of a file 020.txt'; [F]::Write($victim, [F]::Lines('the deleted file', 300, 0)); [F]::FlushVolume()
$id = [F]::Id($victim); $number = $id -band 0xFFFFFFFFFFFF; $runs = [F]::Runs($L + 'index'); "index blocks of /lost/index: " + (($runs | ForEach-Object { "[$($_ -join ' ')]" }) -join ' ')
$name = [Text.Encoding]::Unicode.GetBytes('name of a file 020.txt'); $hex = [F]::Hex($name)
foreach ($r in $runs) { foreach ($c in 0..($r[2] - 1)) { $at = ($r[1] + $c) * 4096; $b = [F]::Raw($at, 4096); if ([F]::Hex($b).Contains($hex)) { "old index block at $at $([F]::Hex($b))" } } }
"victim record $number sequence $($id -shr 48) at $([F]::RecordAt($number))"; Old 'victim record' ([F]::RecordAt($number)) 1024
[F]::Delete($victim); [F]::Remount()
$n = Reuse ($L + 'index2') $number { param($x) [F]::Write($x, [F]::Lines('the file that took the record', 250, 0)) }
"record $number is now $n sequence $([F]::Id($n) -shr 48)"
# a file with an attribute list, whose extension record is freed and used by another file with streams of the same names
[F]::Text($L + 'list.bin', 'the unnamed stream of the old file'); foreach ($k in 0..23) { [F]::Text($L + "list.bin:s$k", "old file, stream $k") }
[F]::FlushVolume(); $a = [F]::RecordAt([F]::Number($L + 'list.bin')); "list.bin record $([F]::Number($L + 'list.bin')) at $a"; $old1 = [F]::Raw($a, 1024); "old list record at $a $([F]::Hex($old1))"
$free = @(); $held = @{}; foreach ($k in 24..2000) { $b = [F]::Raw([F]::RecordAt($k), 1024); if ([Text.Encoding]::ASCII.GetString($b, 0, 4) -ne 'FILE') { break }; if (([BitConverter]::ToInt64($b, 32) -band 0xFFFFFFFFFFFF) -eq [F]::Number($L + 'list.bin') -and ($b[22] -band 1)) { $free += $k; $x = [Text.Encoding]::Unicode.GetString($b); $held[$k] = @(0..23 | Where-Object { $x -cmatch "s$_(?!\d)" }); "extension record $k holds the streams $($held[$k])" } }
"extension records of list.bin: $free"
foreach ($k in 23..0) { [F]::Delete($L + "list.bin:s$k") }; [F]::Remount()
$e = @($free | Where-Object { -not ([F]::Raw([F]::RecordAt($_), 1024)[22] -band 1) })[0]; $n = Reuse ($L + 'list2') $e { param($x) [F]::Text($x, 'a new file'); foreach ($q in $held[$e]) { [F]::Text("${x}:s$q", "NEW file, stream $q") } }
"record $e is now $n sequence $([F]::Id($n) -shr 48) with the streams $($held[$e])"
# a file that is deleted while its record's second sector holds content
[F]::Write($L + 'torn.txt', [F]::Lines('the file whose record is freed', 600, 0)); [F]::FlushVolume(); $t = [F]::Number($L + 'torn.txt'); "torn record $t"; Old 'torn record' ([F]::RecordAt($t)) 1024
[F]::Delete($L + 'torn.txt'); [F]::FlushVolume(); "after the deletion: $([F]::Hex([F]::Raw([F]::RecordAt($t), 1024)))"
# a folder with a reparse point whose value has a cluster of its own, among plain files
[F]::Folder($L + 'reparse'); foreach ($k in 0..9) { [F]::Text($L + "reparse\f$k.txt", "beside the link $k") }
$t = 'C:\' + (('a' * 99 + '\') * 20) + 'end'; $sub = [Text.Encoding]::Unicode.GetBytes('\??\' + $t); $print = [Text.Encoding]::Unicode.GetBytes($t); [F]::Write($L + 'reparse\f5-link', [byte[]]::new(0))
$w = { param($x) [BitConverter]::GetBytes([uint16]$x) }; [F]::Reparse($L + 'reparse\f5-link', [byte[]]([BitConverter]::GetBytes(0xA000000CL)[0..3] + (& $w (12 + $sub.Length + $print.Length)) + (& $w 0) + (& $w 0) + (& $w $sub.Length) + (& $w $sub.Length) + (& $w $print.Length) + (0, 0, 0, 0) + $sub + $print))
# plain files for single edits
foreach ($n in 'links', 'flag', 'nosecurity') { [F]::Write($L + "$n.txt", [F]::Lines("/lost/$n.txt", 100, 0)) }
# a file whose names fill more than one record: its attribute list
[F]::Text($L + 'listflags.txt', 'the content of listflags.txt'); foreach ($k in 0..7) { [F]::Link($L + "a name of listflags.txt that is long enough to fill the record $k.txt", $L + 'listflags.txt') }
