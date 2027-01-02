Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using Microsoft.Win32.SafeHandles;
public static class Mover {
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool DeviceIoControl(SafeFileHandle h, uint c, byte[] i, int n, IntPtr o, int m, out int r, IntPtr v);
  // every second cluster of the file goes to a place of its own behind it: the call of a defragmenter, FSCTL_MOVE_FILE
  public static void Odd(SafeFileHandle volume, SafeFileHandle file, int clusters, long free) {
    var b = new byte[32]; int r; BitConverter.GetBytes(file.DangerousGetHandle().ToInt64()).CopyTo(b, 0); BitConverter.GetBytes(1).CopyTo(b, 24);
    for (int k = 1; k < clusters; k += 2) { BitConverter.GetBytes((long)k).CopyTo(b, 8); BitConverter.GetBytes(free + k / 2).CopyTo(b, 16); if (!DeviceIoControl(volume, 0x90074, b, 32, IntPtr.Zero, 0, out r, IntPtr.Zero)) throw new Exception("move " + k + ": " + Marshal.GetLastWin32Error()); } }
}
'@
$C = $P + 'cases\'
foreach ($id in 'NTFS-VAL-ATTRLIST-010', 'NTFS-VAL-ATTRLIST-011') { [F]::Folder($C + $id) }; [F]::Folder($C + 'NTFS-VAL-ATTRLIST-010\folder')
# the free space of the volume becomes single clusters: a large file, a place for half of it, all else filled; then every second cluster of the file moves there
$n = 36000; [F]::Write($P + 'comb.bin', [byte[]]::new($n * 1024)); [F]::Write($P + 'room.bin', [byte[]]::new($n * 512)); [F]::FlushVolume(); $free = [F]::Runs($P + 'room.bin'); if (@($free).Count -ne 1 -or @([F]::Runs($P + 'comb.bin')).Count -ne 1) { throw 'not in one piece' }
$size = 4194304; $k = 0; while ($size -ge 1024) { $f = $P + "filler$k.bin"; try { [F]::Write($f, [byte[]]::new($size)); $k++ } catch { if ("$_" -notmatch ': 112 ') { throw }; if (Test-Path -LiteralPath $f) { [F]::Delete($f) }; $size = [int]($size / 2) } }
[F]::Delete($P + 'room.bin'); [F]::Remount(); $v = [F]::Open('\\.\T:', 0xC0000000, 3, 0); $h = [F]::Open($P + 'comb.bin', 0xC0000000, 3, 0); [Mover]::Odd($v, $h, $n, $free[0][1]); $h.Dispose(); $v.Dispose(); [F]::FlushVolume(); [F]::Remount()
"fillers $k; comb: $([F]::Runs($P + 'comb.bin').Count) runs"
# a compressed file in many pieces
$d = $C + 'NTFS-VAL-ATTRLIST-011\'; $h = [F]::Open($d + 'subject', 0xC0000000, 1, 0); [F]::Compress($h); $r = [Random]::new(5)
foreach ($u in 0..299) { $b = [F]::Lines("unit $u of the compressed file", 16384, $u * 256); $x = [byte[]]::new(3000 + 16 * ($u % 40)); $r.NextBytes($x); $x.CopyTo($b, 0); [F]::WriteAt($h, $u * 16384, $b); if ($u % 8 -eq 7) { [F]::Flush($h) } }; [F]::Flush($h); $h.Dispose(); "compressed file: $([F]::Runs($d + 'subject').Count) runs"
# what is still free in one piece goes to another file
[F]::Write($P + 'more.bin', [byte[]]::new(4194304)); "more: $([F]::Runs($P + 'more.bin').Count) runs"
# many files in one folder: the folder's index blocks are spread over the single clusters
$d = $C + 'NTFS-VAL-ATTRLIST-010\folder\'; foreach ($k in 0..2499) { [F]::Text($d + ('a name that takes much room in the index {0:d5} {1}.txt' -f $k, ('n' * 120)), "file $k") }; "folder: $([F]::Runs($C + 'NTFS-VAL-ATTRLIST-010\folder').Count) runs"
