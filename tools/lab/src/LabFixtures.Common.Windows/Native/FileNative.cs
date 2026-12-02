using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace LabFixtures.Native;

/// <summary>
/// What both builders need without a .NET API: extended attributes, reparse points, the change time, named streams, hard links,
/// privileges, integrity streams and volume flushes. The NTFS- and ReFS-only calls are in each generator.
/// </summary>
[SupportedOSPlatform("windows")]
public static unsafe class FileNative
{
    /// <summary>A path the Win32 calls take beyond MAX_PATH: \\?\ in front of a long absolute one.</summary>
    public static string Long(string path) =>
        path.Length >= 248 && !path.StartsWith(@"\\", StringComparison.Ordinal) && Path.IsPathFullyQualified(path) ? @"\\?\" + path : path;

    /// <summary>Backup semantics so directories open too; the reparse point itself is opened, not its target.</summary>
    public static SafeFileHandle Open(string path, uint access)
    {
        var h = Win32.CreateFile(Long(path), access | 0x100000, Win32.ShareAll, 0, Win32.OpenExisting, Win32.FlagBackupSemantics | Win32.FlagOpenReparsePoint, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return h;
    }

    public static byte[] Control(SafeFileHandle h, uint code, byte[]? input, int outputLength, string what)
    {
        var output = new byte[outputLength];
        if (!Win32.DeviceIoControl(h, code, input, input is null ? 0 : (uint)input.Length, output, (uint)outputLength, out var returned, 0))
        {
            throw new IOException($"{what} failed: {Marshal.GetLastPInvokeError()}");
        }

        Array.Resize(ref output, (int)returned);
        return output;
    }

    /// <summary>
    /// FILE_BASIC_INFO: creation, last access, last write and change time (FILETIME, UTC) and the attributes, through the handle so the
    /// change time, which .NET does not expose, is included.
    /// </summary>
    public static long[] BasicInfo(string path)
    {
        using var h = Open(path, 0x80);
        var info = new long[5];
        if (!Win32.GetFileInformationByHandleEx(h, 0, info, 40))
        {
            throw new IOException($"GetFileInformationByHandleEx failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return info;
    }

    /// <summary>Sets one extended attribute; flags is 0 or 0x80 (FILE_NEED_EA). An empty value deletes it.</summary>
    public static void SetEa(string path, string name, byte flags, byte[] value)
    {
        var nameBytes = Encoding.ASCII.GetBytes(name);
        var buffer = new byte[(8 + nameBytes.Length + 1 + value.Length + 3) & ~3];
        buffer[4] = flags;
        buffer[5] = (byte)nameBytes.Length;
        BitConverter.GetBytes((ushort)value.Length).CopyTo(buffer, 6);
        nameBytes.CopyTo(buffer, 8);
        value.CopyTo(buffer, 8 + nameBytes.Length + 1);
        using var h = Open(path, 0x10);
        var status = Win32.NtSetEaFile(h, out _, buffer, (uint)buffer.Length);
        if (status != 0)
        {
            throw new IOException($"NtSetEaFile failed for {path}: 0x{status:X8}");
        }
    }

    public readonly record struct Ea(byte Flags, string Name, byte[] Value);

    /// <summary>Every extended attribute; none where the file has none or the file system has no EAs.</summary>
    public static List<Ea> QueryEa(string path)
    {
        var result = new List<Ea>();
        var buffer = new byte[0x20000];
        int end;
        using (var h = Open(path, 0x8))
        {
            var status = Win32.NtQueryEaFile(h, out var iosb, buffer, (uint)buffer.Length, false, 0, 0, 0, true);
            // No EAs on the file, or a file system version without EAs (invalid device request, not supported).
            if (status is unchecked((int)0xC0000052) or unchecked((int)0x80000012) or unchecked((int)0xC0000010) or unchecked((int)0xC00000BB))
            {
                return result;
            }

            if (status != 0)
            {
                throw new IOException($"NtQueryEaFile failed for {path}: 0x{status:X8}");
            }

            // Only the bytes the call reported are parsed.
            end = (int)Math.Clamp((long)iosb.Information, 0, buffer.Length);
        }

        if (end == 0)
        {
            return result;
        }

        // FILE_FULL_EA_INFORMATION: NextEntryOffset (u32), Flags, EaNameLength, EaValueLength (u16), name, NUL, value.
        var position = 0;
        while (true)
        {
            if (position > end - 8)
            {
                throw BadEa(path, position);
            }

            var next = BitConverter.ToUInt32(buffer, position);
            int nameLength = buffer[position + 5];
            int valueLength = BitConverter.ToUInt16(buffer, position + 6);
            var entryLength = 8 + nameLength + 1 + valueLength;
            if (entryLength > end - position)
            {
                throw BadEa(path, position);
            }

            var name = Encoding.ASCII.GetString(buffer, position + 8, nameLength);
            result.Add(new Ea(buffer[position + 4], name, buffer.AsSpan(position + 8 + nameLength + 1, valueLength).ToArray()));
            if (next == 0)
            {
                break;
            }

            if (next < entryLength || (next & 3) != 0 || next >= (uint)(end - position))
            {
                throw BadEa(path, position);
            }

            position += (int)next;
        }

        return result;
    }

    private static InvalidDataException BadEa(string path, int position) =>
        new($"NtQueryEaFile returned a malformed EA entry at offset {position} for {path}");

    public sealed record Reparse(uint Tag, int DataLength, string? SubstituteName, string? PrintName, int Flags)
    {
        public string TagText => $"0x{Tag:X8}";

        public bool IsLink => SubstituteName is not null;
    }

    /// <summary>The reparse point: tag, data length and, for symbolic links and junctions, the substitute name, print name and flags.</summary>
    public static Reparse QueryReparse(string path)
    {
        var buffer = ReparseBuffer(path);
        if (buffer.Length < 8)
        {
            throw new InvalidDataException($"FSCTL_GET_REPARSE_POINT returned {buffer.Length} bytes for {path}");
        }

        var tag = BitConverter.ToUInt32(buffer, 0);
        var length = BitConverter.ToUInt16(buffer, 4);
        if (tag is 0xA000000C or 0xA0000003)
        {
            // Symbolic link: 4 name fields and Flags after the header (PathBuffer at 20); mount point: 4 name fields (PathBuffer at 16).
            var names = tag == 0xA000000C ? 20 : 16;
            if (buffer.Length < names)
            {
                throw new InvalidDataException($"FSCTL_GET_REPARSE_POINT returned a short link buffer for {path}");
            }

            var substitute = PathName(buffer, names, BitConverter.ToUInt16(buffer, 8), BitConverter.ToUInt16(buffer, 10), path);
            var print = PathName(buffer, names, BitConverter.ToUInt16(buffer, 12), BitConverter.ToUInt16(buffer, 14), path);
            return new Reparse(tag, length, substitute, print, tag == 0xA000000C ? (int)BitConverter.ToUInt32(buffer, 16) : 0);
        }

        return new Reparse(tag, length, null, null, 0);
    }

    private static string PathName(byte[] buffer, int pathBuffer, int offset, int length, string path)
    {
        if ((long)pathBuffer + offset + length > buffer.Length)
        {
            throw new InvalidDataException($"FSCTL_GET_REPARSE_POINT name at {offset}+{length} lies outside the buffer for {path}");
        }

        return Encoding.Unicode.GetString(buffer, pathBuffer + offset, length);
    }

    /// <summary>The whole reparse buffer {tag, length, reserved, data} as hex.</summary>
    public static string ReparseBytes(string path) => Convert.ToHexString(ReparseBuffer(path));

    private static byte[] ReparseBuffer(string path)
    {
        using var h = Open(path, 0x80);
        return Control(h, 0x900A8, null, 0x4000, $"FSCTL_GET_REPARSE_POINT on {path}");
    }

    /// <summary>Raw stream names as FindFirstStreamW gives them (":name:$DATA", "::$DATA", ...).</summary>
    public static List<(string Name, long Size)> RawStreams(string path)
    {
        const int ErrorHandleEof = 38;
        var result = new List<(string, long)>();
        using var find = Win32.FindFirstStream(Long(path), 0, out var data, 0);
        if (find.IsInvalid)
        {
            var error = Marshal.GetLastPInvokeError();
            // ERROR_HANDLE_EOF: no streams at all (a directory without named streams).
            if (error == ErrorHandleEof)
            {
                return result;
            }

            throw new IOException($"FindFirstStreamW failed for {path}: {error}");
        }

        do
        {
            result.Add((new string(data.Name), data.Size));
        }
        while (Win32.FindNextStream(find, out data));

        var last = Marshal.GetLastPInvokeError();
        if (last != ErrorHandleEof)
        {
            throw new IOException($"FindNextStreamW failed for {path}: {last}");
        }

        return result;
    }

    public static void HardLink(string link, string existing)
    {
        if (!Win32.CreateHardLink(Long(link), Long(existing), 0))
        {
            throw new IOException($"CreateHardLink {link} failed: {Marshal.GetLastPInvokeError()}");
        }
    }

    /// <summary>
    /// Enables a privilege the process token holds but has disabled (LocalSystem's tokens hold SeRestorePrivilege disabled; an elevated
    /// SSH logon has it enabled).
    /// </summary>
    public static void EnablePrivilege(string name)
    {
        var opened = Win32.OpenProcessToken(Win32.GetCurrentProcess(), 0x28, out var token);
        using (token)
        {
            if (!opened)
            {
                throw new IOException($"OpenProcessToken failed: {Marshal.GetLastPInvokeError()}");
            }

            Adjust(token, name);
        }
    }

    private static void Adjust(SafeKernelHandle token, string name)
    {
        if (!Win32.LookupPrivilegeValue(null, name, out var luid))
        {
            throw new IOException($"LookupPrivilegeValue {name} failed: {Marshal.GetLastPInvokeError()}");
        }

        // TOKEN_PRIVILEGES with one LUID_AND_ATTRIBUTES: count, LUID, SE_PRIVILEGE_ENABLED.
        var state = new byte[16];
        BitConverter.GetBytes(1).CopyTo(state, 0);
        BitConverter.GetBytes(luid).CopyTo(state, 4);
        BitConverter.GetBytes(2).CopyTo(state, 12);
        // AdjustTokenPrivileges succeeds without enabling a privilege the token lacks; that case sets ERROR_NOT_ALL_ASSIGNED (1300).
        // The generated stub clears the last error before the call, so 0 here means every privilege was assigned.
        var ok = Win32.AdjustTokenPrivileges(token, false, state, 16, 0, 0);
        var error = Marshal.GetLastPInvokeError();
        if (!ok || error != 0)
        {
            throw new IOException($"AdjustTokenPrivileges {name} failed: {error}");
        }
    }

    /// <summary>
    /// FSCTL_GET_INTEGRITY_INFORMATION (what Get-FileIntegrity reads): true or false, or null where the file system has no integrity
    /// streams (NTFS) or the query is refused.
    /// </summary>
    public static bool? GetIntegrity(string path)
    {
        try
        {
            using var h = Open(path, 0x80);
            var output = new byte[16];
            if (!Win32.DeviceIoControl(h, 0x9027C, null, 0, output, 16, out var returned, 0) || returned < 2)
            {
                return null;
            }

            return BitConverter.ToUInt16(output, 0) != 0;
        }
        catch (IOException)
        {
            return null;
        }
    }

    /// <summary>
    /// FSCTL_SET_INTEGRITY_INFORMATION (what Set-FileIntegrity -Enable does): CRC64 (2) on, none (0) off. Directories pass it on to
    /// what is created in them.
    /// </summary>
    public static void SetIntegrity(string path, bool enable)
    {
        using var h = Open(path, Win32.GenericRead | Win32.GenericWrite);
        var input = new byte[8];
        BitConverter.GetBytes((ushort)(enable ? 2 : 0)).CopyTo(input, 0);
        Control(h, 0x9C280, input, 0, $"FSCTL_SET_INTEGRITY_INFORMATION on {path}");
    }

    /// <summary>Flushes a volume (what Write-VolumeCache does): FlushFileBuffers on the volume handle.</summary>
    public static void FlushVolume(char letter)
    {
        using var h = Win32.CreateFile($@"\\.\{letter}:", Win32.GenericRead | Win32.GenericWrite, Win32.ShareAll, 0, Win32.OpenExisting, 0, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"Opening volume {letter}: failed: {Marshal.GetLastPInvokeError()}");
        }

        if (!Win32.FlushFileBuffers(h))
        {
            throw new IOException($"Flushing volume {letter}: failed: {Marshal.GetLastPInvokeError()}");
        }
    }

    public static int ClusterSize(char letter)
    {
        if (!Win32.GetDiskFreeSpace($@"{letter}:\", out var sectorsPerCluster, out var bytesPerSector, out _, out _))
        {
            throw new IOException($"GetDiskFreeSpace failed for {letter}: {Marshal.GetLastPInvokeError()}");
        }

        return (int)(sectorsPerCluster * bytesPerSector);
    }

    public static string? FileSystemName(char letter)
    {
        var name = stackalloc char[64];
        return Win32.GetVolumeInformation($@"{letter}:\", null, 0, out _, out _, out _, name, 64) ? new string(name) : null;
    }

    /// <summary>The volume serial number (from the handle of a file or directory on it).</summary>
    public static uint VolumeSerial(string path)
    {
        using var h = Open(path, 0x80);
        if (!Win32.GetFileInformationByHandle(h, out var info))
        {
            throw new IOException($"GetFileInformationByHandle failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return info.VolumeSerial;
    }

    /// <summary>Moves the system clock (what Set-Date -Adjust does); needs SeSystemtimePrivilege, which is enabled first.</summary>
    public static void AdjustClock(TimeSpan by)
    {
        EnablePrivilege("SeSystemtimePrivilege");
        var now = DateTime.UtcNow + by;
        var time = new Win32.SystemTime
        {
            Year = (ushort)now.Year, Month = (ushort)now.Month, Day = (ushort)now.Day, Hour = (ushort)now.Hour,
            Minute = (ushort)now.Minute, Second = (ushort)now.Second, Milliseconds = (ushort)now.Millisecond,
        };
        if (!Win32.SetSystemTime(time))
        {
            throw new IOException($"SetSystemTime failed: {Marshal.GetLastPInvokeError()}");
        }
    }
}