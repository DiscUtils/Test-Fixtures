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
# a file of more than 65536 runs: written in one piece, then every second cluster is moved away
$d = $C + 'NTFS-VAL-DATA-023\'; [F]::Folder($d); $n = 66000; $b = [byte[]]::new($n * 512); foreach ($k in 0..($n - 1)) { [BitConverter]::GetBytes([long]$k).CopyTo($b, $k * 512); [BitConverter]::GetBytes([long]$k).CopyTo($b, $k * 512 + 504) }
[F]::Write($d + 'free', [byte[]]::new($n * 256)); [F]::Write($d + 'subject', $b); [F]::FlushVolume(); $free = [F]::Runs($d + 'free'); "room $($free | ForEach-Object { "[$_]" }), subject $([F]::Runs($d + 'subject') | ForEach-Object { "[$_]" })"
if (@($free).Count -ne 1) { throw 'the room is not one run' }; [F]::Delete($d + 'free'); [F]::Remount()
$v = [F]::Open('\\.\T:', 0xC0000000, 3, 0); $h = [F]::Open($d + 'subject', 0xC0000000, 3, 0); [Mover]::Odd($v, $h, $n, $free[0][1]); $h.Dispose(); $v.Dispose(); "runs of subject: $([F]::Runs($d + 'subject').Count)"
