$C = $P + 'cases\'
# a relative symbolic link with the names . and .. in its target
$d = $C + 'NTFS-VAL-REPARSE-011\'; [F]::Folder($d); foreach ($n in 'sub', 'a') { [F]::Folder($d + $n) }; [F]::Text($d + 'target.txt', 'the file that the link names')
[F]::Symlink($d + 'sub\link', '..\.\a\..\target.txt', $false); "through the link: $([IO.File]::ReadAllText('T:\cases\NTFS-VAL-REPARSE-011\sub\link'))"
# a file with two names that became a symbolic link through the first: the folder entry of the second keeps what it had
$d = $C + 'NTFS-VAL-REPARSE-013\'; [F]::Folder($d); [F]::Folder($d + 'other'); [F]::Text($d + 'target.txt', 'the file that both names lead to'); [F]::Write($d + 'first', [byte[]]::new(0)); [F]::Link($d + 'other\second', $d + 'first'); [F]::Remount()
$t = 'T:\cases\NTFS-VAL-REPARSE-013\target.txt'; $sub = [Text.Encoding]::Unicode.GetBytes('\??\' + $t); $print = [Text.Encoding]::Unicode.GetBytes($t); $w = { param($x) [BitConverter]::GetBytes([uint16]$x) }
[F]::Reparse($d + 'first', [byte[]]([BitConverter]::GetBytes(0xA000000CL)[0..3] + (& $w (12 + $sub.Length + $print.Length)) + (& $w 0) + (& $w 0) + (& $w $sub.Length) + (& $w $sub.Length) + (& $w $print.Length) + (0, 0, 0, 0) + $sub + $print))
"through the second name: $([IO.File]::ReadAllText('T:\cases\NTFS-VAL-REPARSE-013\other\second'))"
# a link to a share
$d = $C + 'NTFS-VAL-REPARSE-014\'; [F]::Folder($d); cmd /c "mklink /D T:\cases\NTFS-VAL-REPARSE-014\share \\server.example\share\folder"; cmd /c "mklink T:\cases\NTFS-VAL-REPARSE-014\file.txt \\server.example\share\folder\file.txt"
foreach ($n in 'share', 'file.txt') { fsutil reparsepoint query "T:\cases\NTFS-VAL-REPARSE-014\$n" }
# a file whose last run ends at the last cluster of the volume: a program that moves clusters (a defragmenter) puts it there
$d = $C + 'NTFS-VAL-DATA-027\'; [F]::Folder($d); [F]::Write($d + 'subject', [F]::Lines('/cases/NTFS-VAL-DATA-027/subject', 10000, 0)); [F]::FlushVolume()
$b = [F]::Raw(0, 512); $all = [long][math]::Floor([BitConverter]::ToInt64($b, 40) / $b[13]); $v = [F]::Open('\\.\T:', 0xC0000000, 3, 0); $h = [F]::Open($d + 'subject', 0xC0000000, 3, 0)
$null = [F]::Control($v, 0x90074, [byte[]]([BitConverter]::GetBytes([long]$h.DangerousGetHandle()) + [BitConverter]::GetBytes([long]0) + [BitConverter]::GetBytes([long]($all - 3)) + [BitConverter]::GetBytes([long]3)), 0); $h.Dispose(); $v.Dispose()
"clusters of the volume: $all; subject: $([F]::Runs($d + 'subject') | ForEach-Object { "[$_]" })"
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class Lz {
  [DllImport("ntdll.dll")] static extern uint RtlGetCompressionWorkSpaceSize(ushort f, out uint a, out uint b);
  [DllImport("ntdll.dll")] static extern uint RtlCompressBuffer(ushort f, byte[] i, int n, byte[] o, int m, uint chunk, out int r, byte[] w);
  public static int Size(byte[] b) { uint x, y; RtlGetCompressionWorkSpaceSize(2, out x, out y); var o = new byte[b.Length * 2]; int r; uint s = RtlCompressBuffer(2, b, b.Length, o, o.Length, 4096, out r, new byte[x]); if (s > 0x7fffffff && s != 0) throw new Exception("RtlCompressBuffer " + s.ToString("x")); return r; }
  // a whole unit: random letters of the given number, then one repeated line
  public static byte[] Unit(int noise, int seed) { var b = new byte[65536]; var q = new Random(seed); for (int k = 0; k < b.Length; k++) b[k] = k < noise ? (byte)q.Next(256) : (byte)"one line that repeats itself\n"[k % 29]; return b; }
}
'@
function Put($name, $bytes) { [F]::Write($name, [byte[]]::new(0)); $h = [F]::Open($name, 0xC0000000, 3, 0); [F]::Compress($h); [F]::WriteAt($h, 0, $bytes); [F]::Flush($h); $h.Dispose(); "$name $($bytes.Length) runs $([F]::Runs($name) | ForEach-Object { "[$_]" })" }
# a last unit with something behind the end of the file: a program that maps the file can write there
$d = $C + 'NTFS-VAL-COMPRESS-012\'; [F]::Folder($d)
Put ($d + 'mapped') ([F]::Lines('/cases/NTFS-VAL-COMPRESS-012/mapped', 70001, 0))
$m = [IO.MemoryMappedFiles.MemoryMappedFile]::CreateFromFile('T:\cases\NTFS-VAL-COMPRESS-012\mapped', 'Open'); $a = $m.CreateViewAccessor(); $x = [Text.Encoding]::ASCII.GetBytes('written through the mapping behind the end of the file'); $a.WriteArray(70016, $x, 0, $x.Length); $a.Write(65536, [byte]88); $a.Flush(); $a.Dispose(); $m.Dispose()
# units whose chunks end at the end of a cluster, with no room for the two zero bytes
$d = $C + 'NTFS-VAL-COMPRESS-013\'; [F]::Folder($d); $found = 0
foreach ($seed in 1..40) { foreach ($noise in 0..4000) { $b = [Lz]::Unit($noise, $seed); $z = [Lz]::Size($b); if ($z % 4096 -eq 0) { "noise $noise seed $seed gives $z bytes"; Put ($d + "exact-$found") ([byte[]]($b + [Lz]::Unit(0, 1)[0..999])); $found++; break } }; if ($found -ge 4) { break } }
"units of a whole number of clusters: $found"
# What a disk with a lost write is made of: a file with a non-resident attribute list. The old bytes of its record and of the list are printed, then its streams
# are deleted and another file takes one of its extension records, with streams of the same names. The disk here is sound.
[F]::Folder($P + 'lost'); [F]::Folder($P + 'lost\list2'); $L = $P + 'lost\'; [F]::Text($L + 'list.bin', 'the unnamed stream of the old file'); foreach ($k in 0..23) { [F]::Text($L + "list.bin:s$k", "old file, stream $k") }
[F]::FlushVolume(); $own = [F]::Number($L + 'list.bin'); $a = [F]::RecordAt($own); $r = [F]::Raw($a, 1024); "record of list.bin: $own"; "old list record at $a $([F]::Hex($r))"
$o = [BitConverter]::ToUInt16($r, 20); while ([BitConverter]::ToInt32($r, $o) -ne 0x20) { $o += [BitConverter]::ToInt32($r, $o + 4) }; if (-not $r[$o + 8]) { throw 'the list is resident' }
$q = $o + [BitConverter]::ToUInt16($r, $o + 32); $n = $r[$q] -band 15; $m = $r[$q] -shr 4; $x = [byte[]]::new(8); [Array]::Copy($r, $q + 1 + $n, $x, 0, $m); $c = [BitConverter]::ToInt64($x, 0) * 4096; "old list value at $c $([F]::Hex([F]::Raw($c, 4096)))"
$held = @{}; foreach ($k in 24..2000) { $b = [F]::Raw([F]::RecordAt($k), 1024); if ([Text.Encoding]::ASCII.GetString($b, 0, 4) -ne 'FILE') { break }; if (([BitConverter]::ToInt64($b, 32) -band 0xFFFFFFFFFFFF) -eq $own -and ($b[22] -band 1)) { $t = [Text.Encoding]::Unicode.GetString($b); $held[$k] = @(0..23 | Where-Object { $t -cmatch "s$_(?!\d)" }); "extension record $k holds the streams $($held[$k])" } }
foreach ($k in 23..0) { [F]::Delete($L + "list.bin:s$k") }; [F]::Remount()
$e = @($held.Keys | Sort-Object | Where-Object { -not ([F]::Raw([F]::RecordAt($_), 1024)[22] -band 1) })[0]
foreach ($k in 0..400) { $f = "$($L)list2\new$('{0:d3}' -f $k).txt"; [F]::Text($f, 'a new file'); if ([F]::Number($f) -eq $e) { break } }; foreach ($z in $held[$e]) { [F]::Text("${f}:s$z", "NEW file, stream $z") }
"record $e is now $f sequence $([F]::Id($f) -shr 48) with the streams $($held[$e])"
