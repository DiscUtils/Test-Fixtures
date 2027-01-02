# Loaded by p2.ps1 before every `tool "script"` step, in the machine: the calls of Windows that PowerShell has no cmdlet for. Errors are thrown.
# $V: the volume, 'T:'. A path given to [F] is a \\?\ path, so names that Win32 would change stay as they are.
if ($env:COMPUTERNAME -ne 'CORPUS2025') { throw 'Only for the corpus machine.' }
$V = 'T:'; $P = '\\?\T:\'
Add-Type -TypeDefinition @'
using System; using System.ComponentModel; using System.IO; using System.Runtime.InteropServices; using System.Text; using Microsoft.Win32.SafeHandles;
public static class F {
  const CharSet U = CharSet.Unicode;
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern SafeFileHandle CreateFileW(string n, uint a, uint s, IntPtr p, uint d, uint f, IntPtr t);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool DeviceIoControl(SafeFileHandle h, uint c, byte[] i, int n, byte[] o, int m, out int r, IntPtr v);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetFileInformationByHandle(SafeFileHandle h, int c, byte[] b, int n);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool GetFileInformationByHandle(SafeFileHandle h, byte[] b);
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern bool CreateHardLinkW(string n, string o, IntPtr s);
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern bool CreateDirectoryW(string n, IntPtr s);
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern bool CreateDirectoryExW(string t, string n, IntPtr s);
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern byte CreateSymbolicLinkW(string n, string t, uint f);
  [DllImport("kernel32.dll", CharSet = U, SetLastError = true)] static extern bool DeleteFileW(string n);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool FlushFileBuffers(SafeFileHandle h);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool ReadFile(SafeFileHandle h, byte[] b, int n, out int r, IntPtr o);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool WriteFile(SafeFileHandle h, byte[] b, int n, out int r, IntPtr o);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetFilePointerEx(SafeFileHandle h, long d, IntPtr n, uint m);
  [DllImport("advapi32.dll", CharSet = U, SetLastError = true)] static extern bool SetFileSecurityW(string n, uint i, byte[] s);
  [DllImport("ntdll.dll")] static extern int RtlAdjustPrivilege(int p, bool e, bool t, out bool o);
  public static void Ok(bool b, string w) { if (!b) { int e = Marshal.GetLastWin32Error(); throw new Win32Exception(e, w + ": " + e + " " + new Win32Exception(e).Message); } }
  public static void Privileges() { bool o; foreach (int p in new[] { 8, 9, 17, 18, 28 }) RtlAdjustPrivilege(p, true, false, out o); }
  // how: 1 new, 2 always new, 3 existing, 4 open or new. flags: 0x02000000 backup, 0x00200000 as the reparse point itself, 0x20000000 no buffer, 0x80000000 through
  public static SafeFileHandle Open(string n, long access, uint how, long flags) { var h = CreateFileW(n, unchecked((uint)access), 7, IntPtr.Zero, how, unchecked((uint)flags) | 0x02000000, IntPtr.Zero); Ok(!h.IsInvalid, "open " + n); return h; }
  public static void Write(string n, byte[] b) { using (var h = Open(n, 0x40000000, 4, 0)) { int r; Ok(WriteFile(h, b, b.Length, out r, IntPtr.Zero), "write " + n); } }
  public static void WriteAt(SafeFileHandle h, long at, byte[] b) { int r; Ok(SetFilePointerEx(h, at, IntPtr.Zero, 0), "seek"); Ok(WriteFile(h, b, b.Length, out r, IntPtr.Zero) && r == b.Length, "write"); }
  public static void Text(string n, string t) { Write(n, Encoding.UTF8.GetBytes(t)); }
  // lines that name the file and their number: 64 bytes each, so that a wrong cluster shows
  public static byte[] Lines(string name, int bytes, int first) { var s = new StringBuilder(); for (int k = first; s.Length < bytes; k++) s.Append((k.ToString("x16") + " " + name).PadRight(63).Substring(0, 63)).Append('\n'); return Encoding.ASCII.GetBytes(s.ToString(0, bytes)); }
  public static void Folder(string n) { Ok(CreateDirectoryW(n, IntPtr.Zero), "folder " + n); }
  public static void Link(string n, string old) { Ok(CreateHardLinkW(n, old, IntPtr.Zero), "link " + n); }
  public static void Symlink(string n, string target, bool folder) { Ok(CreateSymbolicLinkW(n, target, folder ? 1u : 0u) != 0, "symbolic link " + n); }
  public static void Delete(string n) { Ok(DeleteFileW(n), "delete " + n); }
  public static void SetInfo(SafeFileHandle h, int c, byte[] b) { Ok(SetFileInformationByHandle(h, c, b, b.Length), "set information " + c); }
  public static void Allocate(SafeFileHandle h, long n) { SetInfo(h, 5, BitConverter.GetBytes(n)); }
  public static void End(SafeFileHandle h, long n) { SetInfo(h, 6, BitConverter.GetBytes(n)); }
  public static void PosixDelete(SafeFileHandle h) { SetInfo(h, 21, BitConverter.GetBytes(3)); }   // FileDispositionInfoEx: delete, POSIX
  public static byte[] Control(SafeFileHandle h, uint code, byte[] i, int room) { var o = new byte[room]; int r; Ok(DeviceIoControl(h, code, i, i == null ? 0 : i.Length, o, room, out r, IntPtr.Zero), "control 0x" + code.ToString("x")); Array.Resize(ref o, r); return o; }
  public static void Sparse(SafeFileHandle h) { Control(h, 0x900C4, null, 0); }
  public static void Hole(SafeFileHandle h, long from, long to) { var b = new byte[16]; BitConverter.GetBytes(from).CopyTo(b, 0); BitConverter.GetBytes(to).CopyTo(b, 8); Control(h, 0x980C8, b, 0); }
  public static void Compress(SafeFileHandle h) { Control(h, 0x9C040, BitConverter.GetBytes((ushort)1), 0); }
  public static void Reparse(string n, byte[] b) { using (var h = Open(n, 0x40000000, 3, 0x00200000)) Control(h, 0x900A4, b, 0); }
  public static void Security(string n, byte[] sd, uint what) { Ok(SetFileSecurityW(n, what, sd), "security " + n); }
  public static void FlushVolume() { using (var h = Open(@"\\.\T:", 0xC0000000, 3, 0)) Ok(FlushFileBuffers(h), "flush the volume"); }
  // closes the volume; the next open mounts it again, and new files then take freed records from the lowest on
  public static void Remount() { GC.Collect(); GC.WaitForPendingFinalizers(); FlushVolume(); using (var h = Open(@"\\.\T:", 0xC0000000, 3, 0)) { for (int k = 0; ; k++) try { Control(h, 0x90018, null, 0); break; } catch (Win32Exception) { if (k == 40) throw; System.Threading.Thread.Sleep(250); } Control(h, 0x90020, null, 0); } }
  public static void Flush(SafeFileHandle h) { Ok(FlushFileBuffers(h), "flush"); }
  public static long Id(string n) { using (var h = Open(n, 0x80, 3, 0x00200000)) { var b = new byte[52]; Ok(GetFileInformationByHandle(h, b), "information"); return (long)BitConverter.ToUInt32(b, 44) << 32 | BitConverter.ToUInt32(b, 48); } }
  public static long Number(string n) { return Id(n) & 0xFFFFFFFFFFFF; }
  public static byte[] Raw(long at, int n) { using (var h = Open(@"\\.\T:", 0x80000000, 3, 0)) { var b = new byte[n]; int r; Ok(SetFilePointerEx(h, at, IntPtr.Zero, 0), "seek"); Ok(ReadFile(h, b, n, out r, IntPtr.Zero) && r == n, "read the volume"); return b; } }
  // runs of a file, or of a folder's index blocks: vcn, lcn (-1: none), clusters
  public static long[][] Runs(string n) { using (var h = Open(n, 0x80, 3, 0x00200000)) { byte[] o; try { o = Control(h, 0x90073, new byte[8], 1 << 22); } catch (Win32Exception e) { if (e.NativeErrorCode == 38) return new long[0][]; throw; } int c = BitConverter.ToInt32(o, 0); long v = BitConverter.ToInt64(o, 8); var r = new long[c][]; for (int k = 0; k < c; k++) { long x = BitConverter.ToInt64(o, 16 + 16 * k); r[k] = new[] { v, BitConverter.ToInt64(o, 24 + 16 * k), x - v }; v = x; } return r; } }
  public static long RecordAt(long number) { var b = Raw(0, 512); int c = BitConverter.ToUInt16(b, 11) * b[13]; int s = (sbyte)b[64] > 0 ? b[64] * c : 1 << -(sbyte)b[64]; return BitConverter.ToInt64(b, 48) * c + number * s; }   // while $MFT is one run
  public static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
}
'@
[F]::Privileges()
