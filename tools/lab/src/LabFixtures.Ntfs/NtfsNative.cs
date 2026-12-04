using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Security.Cryptography;
using LabFixtures.Native;
using Microsoft.Win32.SafeHandles;

namespace LabFixtures.Ntfs;

/// <summary>The NTFS builder's own native calls: object ids, sparse ranges, compression, ids, security, short names and links.</summary>
[SupportedOSPlatform("windows")]
internal static unsafe class NtfsNative
{
    /// <summary>The 64-bit file id (MFT segment reference: sequence number and record number), the link count and the volume serial.</summary>
    public static (long FileId, int Links, uint VolumeSerial) IdInfo(string path)
    {
        using var h = FileNative.Open(path, 0x80);
        if (!Win32.GetFileInformationByHandle(h, out var info))
        {
            throw new IOException($"GetFileInformationByHandle failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        return (((long)info.IndexHigh << 32) | info.IndexLow, (int)info.Links, info.VolumeSerial);
    }

    /// <summary>FILE_CASE_SENSITIVE_INFO (class 23): 1 or 0; -1 where Windows does not have it.</summary>
    public static int CaseSensitive(string path)
    {
        using var h = FileNative.Open(path, 0x80);
        var info = new long[1];
        return Win32.GetFileInformationByHandleEx(h, 23, info, 4) ? (int)(info[0] & 1) : -1;
    }

    /// <summary>Owner, group and DACL as a self-relative descriptor.</summary>
    public static byte[] Security(string path)
    {
        using var h = FileNative.Open(path, 0x20000);
        var buffer = new byte[0x10000];
        if (!Win32.GetKernelObjectSecurity(h, 7, buffer, (uint)buffer.Length, out var needed))
        {
            throw new IOException($"GetKernelObjectSecurity failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        Array.Resize(ref buffer, (int)needed);
        return buffer;
    }

    /// <summary>FSCTL_GET_OBJECT_ID: object id, birth volume id, birth object id, domain id (64 bytes); null when the file has none.</summary>
    public static byte[]? GetObjectId(string path)
    {
        using var h = FileNative.Open(path, 0);
        var output = new byte[64];
        return Win32.DeviceIoControl(h, 0x9009C, null, 0, output, 64, out _, 0) ? output : null;
    }

    /// <summary>FSCTL_SET_OBJECT_ID with all four ids given (needs SeRestorePrivilege enabled).</summary>
    public static void SetObjectId(string path, byte[] ids)
    {
        using var h = FileNative.Open(path, 0x100);
        FileNative.Control(h, 0x90098, ids, 0, $"FSCTL_SET_OBJECT_ID on {path}");
    }

    /// <summary>FSCTL_CREATE_OR_GET_OBJECT_ID: Windows makes the ids.</summary>
    public static void CreateObjectId(string path)
    {
        using var h = FileNative.Open(path, 0);
        FileNative.Control(h, 0x900C0, null, 64, $"FSCTL_CREATE_OR_GET_OBJECT_ID on {path}");
    }

    /// <summary>FSCTL_QUERY_ALLOCATED_RANGES over the whole file: offset, length pairs.</summary>
    public static List<(long Offset, long Length)> AllocatedRanges(string path, long length)
    {
        var ranges = new List<(long, long)>();
        using var h = Win32.CreateFile(FileNative.Long(path), Win32.GenericRead, Win32.ShareAll, 0, Win32.OpenExisting, Win32.FlagBackupSemantics, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        long start = 0;
        while (start < length)
        {
            var input = new byte[16];
            BitConverter.GetBytes(start).CopyTo(input, 0);
            BitConverter.GetBytes(length - start).CopyTo(input, 8);
            var output = new byte[16 * 512];
            var ok = Win32.DeviceIoControl(h, 0x940CF, input, 16, output, (uint)output.Length, out var returned, 0);
            var error = ok ? 0 : Marshal.GetLastPInvokeError();
            if (!ok && error != 234)
            {
                throw new IOException($"FSCTL_QUERY_ALLOCATED_RANGES failed for {path}: {error}");
            }

            for (var i = 0; i + 16 <= returned; i += 16)
            {
                ranges.Add((BitConverter.ToInt64(output, i), BitConverter.ToInt64(output, i + 8)));
            }

            if (ok || returned == 0)
            {
                break;
            }

            start = ranges[^1].Item1 + ranges[^1].Item2;
        }

        return ranges;
    }

    /// <summary>FSCTL_SET_SPARSE.</summary>
    public static void SetSparse(string path)
    {
        using var h = FileNative.Open(path, Win32.GenericRead | Win32.GenericWrite);
        FileNative.Control(h, 0x900C4, null, 0, $"FSCTL_SET_SPARSE on {path}");
    }

    /// <summary>FSCTL_SET_ZERO_DATA: deallocates the range of a sparse file.</summary>
    public static void ZeroData(string path, long offset, long length)
    {
        using var h = FileNative.Open(path, Win32.GenericRead | Win32.GenericWrite);
        var input = new byte[16];
        BitConverter.GetBytes(offset).CopyTo(input, 0);
        BitConverter.GetBytes(offset + length).CopyTo(input, 8);
        FileNative.Control(h, 0x980C8, input, 0, $"FSCTL_SET_ZERO_DATA on {path}");
    }

    /// <summary>FSCTL_SET_COMPRESSION: 0 none, 1 default (LZNT1).</summary>
    public static void SetCompression(string path, ushort format)
    {
        using var h = FileNative.Open(path, Win32.GenericRead | Win32.GenericWrite);
        FileNative.Control(h, 0x9C040, BitConverter.GetBytes(format), 0, $"FSCTL_SET_COMPRESSION on {path}");
    }

    public static long CompressedSize(string path)
    {
        Marshal.SetLastPInvokeError(0);
        var low = Win32.GetCompressedFileSize(FileNative.Long(path), out var high);
        if (low == 0xFFFFFFFF && Marshal.GetLastPInvokeError() != 0)
        {
            return -1;
        }

        return ((long)high << 32) | low;
    }

    /// <summary>Every name of the file, volume-relative with a leading backslash.</summary>
    public static List<string> HardLinks(string path)
    {
        const int ErrorHandleEof = 38;
        const int ErrorMoreData = 234;
        const int MaxGrowths = 4;
        var names = new List<string>();
        var buffer = new char[1024];
        var growths = 0;
        var longPath = FileNative.Long(path);

        SafeFindHandle find;
        while (true)
        {
            var length = (uint)buffer.Length;
            fixed (char* p = buffer)
            {
                find = Win32.FindFirstFileName(longPath, 0, ref length, p);
            }

            if (!find.IsInvalid)
            {
                break;
            }

            var error = Marshal.GetLastPInvokeError();
            find.Dispose();
            if (error != ErrorMoreData || growths++ == MaxGrowths)
            {
                throw new IOException($"FindFirstFileNameW failed for {path}: {error}");
            }

            buffer = new char[GrowNameBuffer(buffer.Length, length)];
        }

        using (find)
        {
            names.Add(NulTerminated(buffer));
            while (true)
            {
                var length = (uint)buffer.Length;
                bool ok;
                fixed (char* p = buffer)
                {
                    ok = Win32.FindNextFileName(find, ref length, p);
                }

                if (ok)
                {
                    names.Add(NulTerminated(buffer));
                    continue;
                }

                var error = Marshal.GetLastPInvokeError();
                if (error == ErrorHandleEof)
                {
                    break;
                }

                if (error != ErrorMoreData || growths++ == MaxGrowths)
                {
                    throw new IOException($"FindNextFileNameW failed for {path}: {error}");
                }

                // The same name is returned again by the next call with the larger buffer.
                buffer = new char[GrowNameBuffer(buffer.Length, length)];
            }
        }

        return names;
    }

    /// <summary>The next buffer size in chars: what the call asked for or twice the current size, whichever is larger, capped at 64 Ki chars.</summary>
    private static int GrowNameBuffer(int current, uint required)
    {
        var next = Math.Max((long)required, 2L * current) + 16;
        if (current >= 0x10000)
        {
            throw new IOException($"A hard link name needs more than {current} chars");
        }

        return (int)Math.Min(next, 0x10000);
    }

    private static string NulTerminated(char[] buffer)
    {
        var end = Array.IndexOf(buffer, '\0');
        return new string(buffer, 0, end < 0 ? buffer.Length : end);
    }

    /// <summary>The last component of the 8.3 path (the long name itself when there is no short one).</summary>
    public static string? ShortName(string path)
    {
        var buffer = stackalloc char[1024];
        var length = Win32.GetShortPathName(FileNative.Long(path), buffer, 1024);
        if (length is 0 or > 1024)
        {
            return null;
        }

        var full = new string(buffer, 0, (int)length);
        return full[(full.LastIndexOf('\\') + 1)..];
    }

    /// <summary>Named streams of a file or directory: the name without ":$DATA".</summary>
    public static List<string> Streams(string path) =>
        FileNative.RawStreams(path)
            .Select(s => s.Name)
            .Where(n => n.StartsWith(':') && n.EndsWith(":$DATA", StringComparison.Ordinal) && n != "::$DATA")
            .Select(n => n[1..^6])
            .ToList();

    /// <summary>Length and SHA-256 of a file or "file:stream", read through Windows (filters included: deduplication, WOF, EFS).</summary>
    public static (long Length, string Sha256) Hash(string path, bool directory)
    {
        using var h = Win32.CreateFile(FileNative.Long(path), Win32.GenericRead, Win32.ShareAll, 0, Win32.OpenExisting, directory ? Win32.FlagBackupSemantics : 0, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        using var stream = new FileStream(h, FileAccess.Read, 1 << 16);
        using var sha = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var buffer = new byte[1 << 20];
        long total = 0;
        int read;
        while ((read = stream.Read(buffer, 0, buffer.Length)) > 0)
        {
            sha.AppendData(buffer, 0, read);
            total += read;
        }

        return (total, Convert.ToHexString(sha.GetHashAndReset()));
    }

    /// <summary>Writes a file or "file:stream" (created or replaced).</summary>
    public static void WriteAll(string path, byte[] bytes)
    {
        using var h = Win32.CreateFile(FileNative.Long(path), Win32.GenericWrite, Win32.ShareAll, 0, Win32.CreateAlways, Win32.FlagBackupSemantics, 0);
        if (h.IsInvalid)
        {
            throw new IOException($"CreateFile failed for {path}: {Marshal.GetLastPInvokeError()}");
        }

        using var stream = new FileStream(h, FileAccess.Write, 1 << 16);
        stream.Write(bytes);
    }
}