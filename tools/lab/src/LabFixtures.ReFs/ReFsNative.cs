using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Text;
using LabFixtures.Native;

namespace LabFixtures.ReFs;

/// <summary>The ReFS builder's own native calls: block clones, lengths of named streams and EA lists.</summary>
[SupportedOSPlatform("windows")]
internal static class ReFsNative
{
    private static void Duplicate(string source, string target, uint code, Func<long, byte[]> input, string what)
    {
        using var s = FileNative.Open(source, Win32.GenericRead);
        using var t = FileNative.Open(target, Win32.GenericRead | Win32.GenericWrite);
        var bytes = input(s.DangerousGetHandle());
        if (!Win32.DeviceIoControl(t, code, bytes, (uint)bytes.Length, null, 0, out _, 0))
        {
            throw new IOException($"{what} failed for {target}: {Marshal.GetLastPInvokeError()}");
        }

        if (!Win32.FlushFileBuffers(t))
        {
            throw new IOException($"FlushFileBuffers failed for {target}: {Marshal.GetLastPInvokeError()}");
        }
    }

    /// <summary>
    /// Block clone (FSCTL_DUPLICATE_EXTENTS_TO_FILE): the target range shares the source's clusters. Offsets and length are multiples of
    /// the cluster size and the target is already long enough. The target is flushed afterwards.
    /// </summary>
    public static void DuplicateExtents(string source, string target, long sourceOffset, long targetOffset, long length) =>
        Duplicate(source, target, 0x98344, handle =>
        {
            var input = new byte[32];
            BitConverter.GetBytes(handle).CopyTo(input, 0);
            BitConverter.GetBytes(sourceOffset).CopyTo(input, 8);
            BitConverter.GetBytes(targetOffset).CopyTo(input, 16);
            BitConverter.GetBytes(length).CopyTo(input, 24);
            return input;
        }, "FSCTL_DUPLICATE_EXTENTS_TO_FILE");

    /// <summary>
    /// Block clone through FSCTL_DUPLICATE_EXTENTS_TO_FILE_EX (0x983E8; refs.sys RefsDuplicateExtents mode 1). DUPLICATE_EXTENTS_DATA_EX
    /// on x64 (48 bytes): SIZE_T Size, HANDLE FileHandle, source, target and byte count, then DWORD Flags at +40. The target is flushed
    /// afterwards.
    /// </summary>
    public static void DuplicateExtentsEx(string source, string target, long sourceOffset, long targetOffset, long length, uint flags) =>
        Duplicate(source, target, 0x983E8, handle =>
        {
            var input = new byte[48];
            BitConverter.GetBytes(48UL).CopyTo(input, 0);
            BitConverter.GetBytes(handle).CopyTo(input, 8);
            BitConverter.GetBytes(sourceOffset).CopyTo(input, 16);
            BitConverter.GetBytes(targetOffset).CopyTo(input, 24);
            BitConverter.GetBytes(length).CopyTo(input, 32);
            BitConverter.GetBytes(flags).CopyTo(input, 40);
            return input;
        }, "FSCTL_DUPLICATE_EXTENTS_TO_FILE_EX");

    /// <summary>
    /// FSCTL 0x9045C (refs.sys RefsDuplicateCluster; 32-byte input read statically: u64 +0 non-negative, u64 +0x10 byte offset of one
    /// cluster, u32 +0x18 unknown). Returns 0 or the Win32 error, so that a refusal can be recorded.
    /// </summary>
    public static int DuplicateCluster(string path, long first, long clusterOffset, uint third)
    {
        using var h = FileNative.Open(path, Win32.GenericRead | Win32.GenericWrite);
        var input = new byte[32];
        BitConverter.GetBytes(first).CopyTo(input, 0);
        BitConverter.GetBytes(clusterOffset).CopyTo(input, 16);
        BitConverter.GetBytes(third).CopyTo(input, 24);
        if (!Win32.DeviceIoControl(h, 0x9045C, input, 32, null, 0, out _, 0))
        {
            return Marshal.GetLastPInvokeError();
        }

        if (!Win32.FlushFileBuffers(h))
        {
            throw new IOException($"FlushFileBuffers failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return 0;
    }

    /// <summary>Creates (or opens) a file or a named stream ("path:name") and sets its length; flushed.</summary>
    public static void SetLength(string path, long length)
    {
        using var h = Win32.CreateFile(FileNative.Long(path), Win32.GenericRead | Win32.GenericWrite, Win32.ShareAll, 0, Win32.OpenAlways, 0x80, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        if (!Win32.SetFilePointerEx(h, length, 0, 0) || !Win32.SetEndOfFile(h))
        {
            throw new IOException($"Setting the length failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        if (!Win32.FlushFileBuffers(h))
        {
            throw new IOException($"FlushFileBuffers failed for {path}: {Marshal.GetLastPInvokeError()}");
        }
    }

    /// <summary>Sets a list of extended attributes in one NtSetEaFile call and returns its NTSTATUS (0 = success).</summary>
    public static int TrySetEaList(string path, IReadOnlyList<(string Name, byte Flags, byte[] Value)> list)
    {
        using var ms = new MemoryStream();
        long previousEntry = -1;
        foreach (var (nameText, flags, value) in list)
        {
            var name = Encoding.ASCII.GetBytes(nameText);
            var length = (8 + name.Length + 1 + value.Length + 3) & ~3;
            var start = ms.Position;
            if (previousEntry >= 0)
            {
                var end = ms.Position;
                ms.Position = previousEntry;
                ms.Write(BitConverter.GetBytes((uint)(end - previousEntry)));
                ms.Position = end;
            }

            ms.Write(new byte[4]);                       // NextEntryOffset (patched when the next entry is written)
            ms.WriteByte(flags);
            ms.WriteByte((byte)name.Length);
            ms.Write(BitConverter.GetBytes((ushort)value.Length));
            ms.Write(name);
            ms.WriteByte(0);
            ms.Write(value);
            while (ms.Position - start < length)
            {
                ms.WriteByte(0);
            }

            previousEntry = start;
        }

        var buffer = ms.ToArray();
        // FILE_WRITE_EA (0x10) | SYNCHRONIZE, open existing, backup semantics so directories open too.
        using var h = Win32.CreateFile(FileNative.Long(path), 0x100010, Win32.ShareAll, 0, Win32.OpenExisting, Win32.FlagBackupSemantics, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return Win32.NtSetEaFile(h, out _, buffer, (uint)buffer.Length);
    }

    /// <summary>
    /// Named streams as PowerShell's Get-Item -Stream names them: the leading ':' and the ":$DATA" removed, the main stream as ":$DATA"
    /// (a stream snapshot comes out as "name:$SNAPSHOT").
    /// </summary>
    public static List<(string Name, long Size)> PowerShellStreams(string path) =>
        FileNative.RawStreams(path).Select(s =>
        {
            var name = s.Name[1..];
            if (!name.Equals(":$DATA", StringComparison.OrdinalIgnoreCase))
            {
                name = name.Replace(":$DATA", "", StringComparison.Ordinal);
            }

            return (name, s.Size);
        }).ToList();
}
