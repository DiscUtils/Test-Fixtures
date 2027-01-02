using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using LabFixtures.Native;
using Microsoft.Win32.SafeHandles;

namespace Corpus.Ntfs;

/// <summary>
/// ntfsref.exe: the program of the NTFS corpus inside its Windows Server machine. It lists a volume, attaches images, and does the few
/// things for which the server has no command. The Windows calls in Win32.cs, FileNative.cs and NtfsNative.cs are the work of Lasse D.
/// and Olof Lagerkvist (tools/lab on branch main).
/// </summary>
internal static unsafe class Program
{
    private const string Usage = """
        ntfsref list ROOT FIXTURE OUT [again] [first=PATH]
                                                 what Windows shows of the volume, as a view; ROOT ends with a backslash.
                                                 first: PATH below ROOT is listed to and copied away before, as dir and copy do
        ntfsref create FILE BYTES SECTOR         an empty VHDX with logical and physical sectors of that size
        ntfsref child FILE PARENT                an empty differencing disk on PARENT
        ntfsref attach FILE [ro]                 attaches it until detach or shutdown; prints the number of the disk
        ntfsref detach FILE
        ntfsref online VOLUME                    a volume that has no letter is offline while automount is off: this starts it
        ntfsref close VOLUME                     flush, lock, dismount; VOLUME without a backslash at the end
        ntfsref copy DEVICE OUT [BYTES]          the raw bytes of a volume or disk
        ntfsref record VOLUME NUMBER             a file record as FSCTL_GET_NTFS_FILE_RECORD gives it, in hex
        ntfsref txf FILE TEXT commit|cut         writes a file in a transaction; cut: prints OPEN and waits
        ntfsref ea FILE NAME HEX [need]          sets an extended attribute
        ntfsref reparse FILE TAG GUID DATA       sets a reparse point of a third party; all three in hex
        ntfsref objid FILE HEX                   sets the object id (64 bytes)
        """;

    private static int Main(string[] a)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        if (a.Length > 0 && a[0] != "list" && Environment.MachineName != "CORPUS2025") { Console.Error.WriteLine("ntfsref: only for the corpus machine"); return 3; }
        try
        {
            switch (a.FirstOrDefault())
            {
                case "list" when a.Length >= 4:
                    foreach (var f in a.Skip(4).Where(x => x.StartsWith("first=", StringComparison.Ordinal))) CopyFirst(a[1], f[6..]);
                    return new Lister(a[1]).Write(a[2], a[3], a.Contains("again"));
                case "create" when a.Length == 4: VhdxDisk.Create(a[1], ulong.Parse(a[2]), uint.Parse(a[3])); return 0;
                case "child" when a.Length == 3: VhdxDisk.Child(a[1], a[2]); return 0;
                case "attach" when a.Length >= 2: Console.WriteLine(VhdxDisk.Attach(a[1], a.Contains("ro"))); return 0;
                case "detach" when a.Length == 2: VhdxDisk.Detach(a[1]); return 0;
                case "online" when a.Length == 2: { using var h = Device(a[1], 0xC0000000); FileNative.Control(h, 0x56C008, null, 0, "IOCTL_VOLUME_ONLINE"); return 0; }
                case "close" when a.Length == 2: return Close(a[1]);
                case "copy" when a.Length >= 3: return Copy(a[1], a[2], a.Length > 3 ? long.Parse(a[3]) : long.MaxValue);
                case "record" when a.Length == 3: return Record(a[1], long.Parse(a[2]));
                case "txf" when a.Length == 4: return Txf(a[1], a[2], a[3] == "cut");
                case "ea" when a.Length >= 4: FileNative.SetEa(a[1], a[2], (byte)(a.Contains("need") ? 0x80 : 0), Convert.FromHexString(a[3])); return 0;
                case "reparse" when a.Length == 5:
                    using (var h = FileNative.Open(a[1], 0x100))
                    {
                        var d = Convert.FromHexString(a[4]);
                        FileNative.Control(h, 0x900A4, [.. BitConverter.GetBytes(Convert.ToUInt32(a[2], 16)), .. BitConverter.GetBytes(d.Length), .. Convert.FromHexString(a[3]), .. d], 0, "FSCTL_SET_REPARSE_POINT");
                    }
                    return 0;
                case "objid" when a.Length == 3: FileNative.EnablePrivilege("SeRestorePrivilege"); LabFixtures.Ntfs.NtfsNative.SetObjectId(a[1], Convert.FromHexString(a[2].PadRight(128, '0'))); return 0;
                default: Console.Error.WriteLine(Usage); return 2;
            }
        }
        catch (Exception e) when (e is IOException or InvalidDataException or UnauthorizedAccessException) { Console.Error.WriteLine("ntfsref: " + e.Message); return 1; }
    }

    /// <summary>
    /// Some volumes with broken runs or sizes: the driver never returns when the lister is the first to open the broken file, and does after
    /// an ordinary program has had its error. So the folders down to the file are listed and the file is copied. What it answers is not
    /// part of the view.
    /// </summary>
    private static void CopyFirst(string root, string path)
    {
        var copy = Path.GetTempFileName();
        try
        {
            var full = root + path.Replace('/', '\\').TrimStart('\\');
            _ = Directory.GetFileSystemEntries(root);
            _ = Directory.GetFileSystemEntries(Path.GetDirectoryName(full)!);
            File.Copy(full, copy, true);
            Console.WriteLine($"first: copied {path}");
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { Console.WriteLine($"first: {path}: {e.Message}"); }
        finally { File.Delete(copy); }
    }

    private static SafeFileHandle Device(string path, uint access)
    {
        var h = Win32.CreateFile(path, access, 3, 0, Win32.OpenExisting, 0, 0);
        return h.IsInvalid ? throw new IOException($"{path}: {Native.Error(Marshal.GetLastPInvokeError())}") : h;
    }

    private static int Close(string volume)
    {
        using var h = Device(volume, 0xC0000000);
        if (!Win32.FlushFileBuffers(h)) throw new IOException("flush: " + Native.Error(Marshal.GetLastPInvokeError()));
        foreach (var (code, what) in new[] { (0x90018u, "lock"), (0x90020u, "dismount") })
        {
            for (var i = 0; !Win32.DeviceIoControl(h, code, null, 0, null, 0, out _, 0); i++)
            {
                if (i == 20) throw new IOException($"{what}: {Native.Error(Marshal.GetLastPInvokeError())}");
                Thread.Sleep(250);
            }
            Console.WriteLine(what);
        }
        return 0;
    }

    private static int Copy(string device, string output, long limit)
    {
        using var h = Device(device, 0x80000000);
        Win32.DeviceIoControl(h, 0x90083, null, 0, null, 0, out _, 0);      // up to the last sector of the partition, on a volume
        // a disk ends with an error, not with nothing to read: its length is asked. A volume is read to its end, which may lie one sector behind the length it states
        if (device.Contains("PhysicalDrive", StringComparison.OrdinalIgnoreCase)) limit = Math.Min(limit, BitConverter.ToInt64(FileNative.Control(h, 0x7405C, null, 8, "IOCTL_DISK_GET_LENGTH_INFO")));
        using var o = File.Create(output); var b = new byte[1 << 20]; long at = 0;
        while (at < limit)
        {
            if (!Native.Read(h, at, b.AsSpan(0, (int)Math.Min(b.Length, limit - at)), out var n)) throw new IOException($"read at {at}: {Native.Error(Marshal.GetLastPInvokeError())}");
            if (n == 0) break;
            o.Write(b, 0, n); at += n;
        }

        Console.WriteLine(at); return 0;
    }

    private static int Record(string volume, long number)
    {
        using var h = Device(volume, 0x80000000);
        var r = FileNative.Control(h, 0x90068, BitConverter.GetBytes(number), 16384, "FSCTL_GET_NTFS_FILE_RECORD");
        Console.WriteLine($"{BitConverter.ToInt64(r, 0)} {Convert.ToHexStringLower(r.AsSpan(12))}"); return 0;
    }

    private static int Txf(string path, string text, bool cut)
    {
        var t = Native.CreateTransaction(0, 0, 0, 0, 0, 0, null);
        if (t == -1) throw new IOException("CreateTransaction: " + Native.Error(Marshal.GetLastPInvokeError()));
        using (var h = Native.CreateFileTransacted(path, 0x40000000, 0, 0, 1, 0x80, 0, t, 0, 0))
        {
            if (h.IsInvalid) throw new IOException("CreateFileTransacted: " + Native.Error(Marshal.GetLastPInvokeError()));
            RandomAccess.Write(h, Encoding.UTF8.GetBytes(text), 0); Win32.FlushFileBuffers(h);
        }
        if (cut) { Console.WriteLine("OPEN"); Console.Out.Flush(); Thread.Sleep(Timeout.Infinite); }
        if (!Native.CommitTransaction(t)) throw new IOException("CommitTransaction: " + Native.Error(Marshal.GetLastPInvokeError()));
        Console.WriteLine("committed"); return 0;
    }
}

internal static class Words
{
    public static readonly (uint, string)[] Attributes =
    [
        (0x1, "readonly"), (0x2, "hidden"), (0x4, "system"), (0x10, "directory"), (0x20, "archive"), (0x40, "device"), (0x80, "normal"), (0x100, "temporary"), (0x200, "sparse_file"),
        (0x400, "reparse_point"), (0x800, "compressed"), (0x1000, "offline"), (0x2000, "not_content_indexed"), (0x4000, "encrypted"), (0x8000, "integrity_stream"), (0x10000, "virtual"),
        (0x20000, "no_scrub_data"), (0x40000, "ea"), (0x80000, "pinned"), (0x100000, "unpinned"), (0x400000, "recall_on_data_access"),
    ];

    public static readonly (uint, string)[] Features =
    [
        (0x1, "case_sensitive_search"), (0x2, "case_preserved_names"), (0x4, "unicode_on_disk"), (0x8, "persistent_acls"), (0x10, "file_compression"), (0x20, "volume_quotas"),
        (0x40, "sparse_files"), (0x80, "reparse_points"), (0x100, "remote_storage"), (0x200, "returns_cleanup_result_info"), (0x400, "posix_unlink_rename"), (0x800, "bypass_io"), (0x1000, "stream_snapshots"), (0x2000, "case_sensitive_folders"), (0x8000, "volume_is_compressed"),
        (0x10000, "object_ids"), (0x20000, "encryption"), (0x40000, "named_streams"), (0x80000, "read_only_volume"), (0x100000, "sequential_write_once"), (0x200000, "transactions"),
        (0x400000, "hard_links"), (0x800000, "extended_attributes"), (0x1000000, "open_by_file_id"), (0x2000000, "usn_journal"), (0x4000000, "integrity_streams"),
        (0x8000000, "block_refcounting"), (0x10000000, "sparse_vdl"), (0x20000000, "dax_volume"), (0x40000000, "ghosting"),
    ];

    public static string Tag(uint t) => t switch
    {
        0xA0000003 => "mount_point", 0xA000000C => "symlink", 0x80000017 => "wof", 0x80000013 => "dedup", 0x8000001B => "app_exec_link", 0xA000001D => "lx_symlink", 0x80000023 => "af_unix",
        _ => $"unknown_0x{t:x8}",
    };

    /// <summary>Has the name a surrogate without its partner? Such a name is not text, and its code units are shown beside it.</summary>
    public static bool Broken(string s)
    {
        for (var i = 0; i < s.Length; i++)
        {
            if (char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1])) i++;
            else if (char.IsSurrogate(s[i])) return true;
        }
        return false;
    }

    /// <summary>A FILETIME in ISO 8601, all its digits; outside the years 1 to 9999 as seconds and nanoseconds since 1970.</summary>
    public static string Time(long t)
    {
        const long second = 10_000_000, epoch = 11_644_473_600;
        var s = Math.DivRem(t, second, out var part); if (part < 0) { part += second; s--; }
        s -= epoch;
        return s is < -62_135_596_800 or > 253_402_300_799 ? $"@{s}.{part * 100:000000000}"
            : DateTime.UnixEpoch.AddTicks(s * second).ToString("yyyy-MM-dd'T'HH:mm:ss", CultureInfo.InvariantCulture) + $".{part:0000000}Z";
    }
}

/// <summary>The Windows calls that tools/lab does not have.</summary>
internal static unsafe partial class Native
{
    [StructLayout(LayoutKind.Sequential)] private struct IdDescriptor { public uint Size; public int Type; public long Id; public long Rest; }
    [StructLayout(LayoutKind.Sequential)] private struct UnicodeString { public ushort Length, MaximumLength; public char* Buffer; }
    [StructLayout(LayoutKind.Sequential)] private struct ObjectAttributes { public uint Length; public nint Root; public UnicodeString* Name; public uint Attributes; public nint Security, Quality; }

    [LibraryImport("kernel32.dll", SetLastError = true)] private static partial SafeFileHandle OpenFileById(SafeFileHandle volume, in IdDescriptor id, uint access, uint share, nint sa, uint flags);
    [LibraryImport("ntdll.dll")] private static partial int NtOpenFile(out nint h, uint access, in ObjectAttributes o, out Win32.IoStatusBlock io, uint share, uint options);
    [LibraryImport("ntdll.dll")] private static partial int RtlNtStatusToDosError(int status);
    [LibraryImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] private static partial bool ReadFile(SafeFileHandle h, byte* b, int n, out int read, NativeOverlapped* o);
    [LibraryImport("kernel32.dll", EntryPoint = "GetVolumeInformationByHandleW", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)]
    public static partial bool GetVolumeInformationByHandle(SafeFileHandle h, char* label, uint n, out uint serial, out uint longest, out uint flags, char* fs, uint m);
    [LibraryImport("advapi32.dll", EntryPoint = "ConvertSecurityDescriptorToStringSecurityDescriptorW", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool ToSddl(byte[] sd, uint revision, uint what, out nint text, out uint length);
    [LibraryImport("kernel32.dll")] private static partial nint LocalFree(nint p);
    [LibraryImport("ktmw32.dll", SetLastError = true)] public static partial nint CreateTransaction(nint sa, nint uow, uint options, uint isolation, uint flags, uint timeout, [MarshalAs(UnmanagedType.LPWStr)] string? text);
    [LibraryImport("ktmw32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] public static partial bool CommitTransaction(nint t);
    [LibraryImport("kernel32.dll", EntryPoint = "CreateFileTransactedW", SetLastError = true, StringMarshalling = StringMarshalling.Utf16)]
    public static partial SafeFileHandle CreateFileTransacted(string name, uint access, uint share, nint sa, uint disposition, uint flags, nint template, nint transaction, nint version, nint extended);

    [LibraryImport("ntdll.dll")] private static partial int NtQueryInformationFile(SafeFileHandle h, long* io, byte* b, uint n, int cls);
    public static int QueryFile(SafeFileHandle h, byte[] b, int cls) { var io = stackalloc long[2]; fixed (byte* p = b) return NtQueryInformationFile(h, io, p, (uint)b.Length, cls); }

    [LibraryImport("fltlib.dll", StringMarshalling = StringMarshalling.Utf16)] private static partial int FilterAttach(string filter, string volume, nint instance, uint bytes, nint created);
    [LibraryImport("fltlib.dll", StringMarshalling = StringMarshalling.Utf16)] private static partial int FilterDetach(string filter, string volume, nint instance);
    [LibraryImport("kernel32.dll", EntryPoint = "GetFinalPathNameByHandleW", SetLastError = true)] private static partial uint FinalPath(SafeFileHandle h, char* path, uint n, uint flags);

    /// <summary>Puts a file system filter on the volume of an open folder, or takes it off; null, or the error.</summary>
    public static string? Filter(string filter, SafeFileHandle root, bool on)
    {
        FileNative.EnablePrivilege("SeLoadDriverPrivilege");
        var p = stackalloc char[600]; var n = FinalPath(root, p, 600, 2);       // as \Device\HarddiskVolumeN\
        if (n == 0) return Error(Marshal.GetLastPInvokeError());
        var v = new string(p).TrimEnd('\\'); var r = on ? FilterAttach(filter, v, 0, 0, 0) : FilterDetach(filter, v, 0);
        return r == 0 || on && r == unchecked((int)0x801F0012) || !on && r == unchecked((int)0x801F0015) ? null : $"HRESULT_{r:X8}";     // it is on already; it was not on
    }

    public static SafeFileHandle? OpenById(SafeFileHandle volume, long id, uint access, uint flags)
    {
        var h = OpenFileById(volume, new IdDescriptor { Size = (uint)sizeof(IdDescriptor), Id = id }, access, 7, 0, flags);
        if (!h.IsInvalid) return h;
        var e = Marshal.GetLastPInvokeError(); h.Dispose(); Marshal.SetLastPInvokeError(e);
        return null;
    }

    /// <summary>A stream of an open file, such as ":name:$DATA".</summary>
    public static SafeFileHandle? OpenStream(SafeFileHandle file, string name, uint access)
    {
        fixed (char* p = name)
        {
            var u = new UnicodeString { Length = (ushort)(2 * name.Length), MaximumLength = (ushort)(2 * name.Length), Buffer = p };
            var o = new ObjectAttributes { Length = (uint)sizeof(ObjectAttributes), Root = file.DangerousGetHandle(), Name = &u, Attributes = 0x40 };
            var status = NtOpenFile(out var h, access, o, out _, 7, 0x20 | 0x4000 | 0x200000);     // synchronous, for backup, the reparse point itself
            if (status == 0) return new SafeFileHandle(h, true);
            Marshal.SetLastPInvokeError(RtlNtStatusToDosError(status));
            return null;
        }
    }

    public static bool Read(SafeFileHandle h, long at, Span<byte> b, out int n)
    {
        var o = new NativeOverlapped { OffsetLow = (int)at, OffsetHigh = (int)(at >> 32) };
        fixed (byte* p = b) if (ReadFile(h, p, b.Length, out n, &o)) return true;
        return Marshal.GetLastPInvokeError() == 38;     // the end
    }

    public static string? Sddl(byte[] sd)
    {
        if (!ToSddl(sd, 1, 0x7F, out var p, out _)) return null;
        var s = Marshal.PtrToStringUni(p); LocalFree(p); return s;
    }

    public static string Error(int e) => e switch
    {
        1 => "ERROR_INVALID_FUNCTION", 2 => "ERROR_FILE_NOT_FOUND", 3 => "ERROR_PATH_NOT_FOUND", 5 => "ERROR_ACCESS_DENIED", 19 => "ERROR_WRITE_PROTECT", 21 => "ERROR_NOT_READY", 23 => "ERROR_CRC",
        32 => "ERROR_SHARING_VIOLATION", 50 => "ERROR_NOT_SUPPORTED", 87 => "ERROR_INVALID_PARAMETER", 123 => "ERROR_INVALID_NAME", 483 => "ERROR_DEVICE_HARDWARE_ERROR", 1005 => "ERROR_UNRECOGNIZED_VOLUME",
        1117 => "ERROR_IO_DEVICE", 1314 => "ERROR_PRIVILEGE_NOT_HELD", 1392 => "ERROR_FILE_CORRUPT", 1393 => "ERROR_DISK_CORRUPT", 1920 => "ERROR_CANT_ACCESS_FILE", 1921 => "ERROR_CANT_RESOLVE_FILENAME",
        4390 => "ERROR_NOT_A_REPARSE_POINT", 4392 => "ERROR_INVALID_REPARSE_DATA", 4394 => "ERROR_REPARSE_TAG_MISMATCH", 6000 => "ERROR_ENCRYPTION_FAILED", 6002 => "ERROR_FILE_NOT_ENCRYPTED",
        _ => $"WIN32_{e}",
    };
}

internal static unsafe partial class VhdxDisk
{
    [StructLayout(LayoutKind.Sequential)] private struct StorageType { public uint Device; public Guid Vendor; }
    // CREATE_VIRTUAL_DISK_PARAMETERS, version 2 (layout as in VirtualDisk.cs of tools/lab)
    [StructLayout(LayoutKind.Explicit, Size = 128)]
    private struct CreateParameters
    {
        [FieldOffset(0)] public int Version; [FieldOffset(8)] public Guid Id; [FieldOffset(24)] public ulong Size; [FieldOffset(36)] public uint Sector; [FieldOffset(40)] public uint Physical;
        [FieldOffset(48)] public char* Parent;
    }
    [StructLayout(LayoutKind.Sequential)] private struct OpenParameters { public int Version, GetInfoOnly, ReadOnly; public Guid Resiliency; }
    [StructLayout(LayoutKind.Sequential)] private struct AttachParameters { public int Version; public uint Reserved; }

    [LibraryImport("virtdisk.dll", StringMarshalling = StringMarshalling.Utf16)]
    private static partial int CreateVirtualDisk(in StorageType t, string path, uint access, nint sd, uint flags, uint provider, in CreateParameters p, nint o, out SafeFileHandle h);
    [LibraryImport("virtdisk.dll", StringMarshalling = StringMarshalling.Utf16)]
    private static partial int OpenVirtualDisk(in StorageType t, string path, uint access, uint flags, in OpenParameters p, out SafeFileHandle h);
    [LibraryImport("virtdisk.dll")] private static partial int AttachVirtualDisk(SafeFileHandle h, nint sd, uint flags, uint provider, in AttachParameters p, nint o);
    [LibraryImport("virtdisk.dll")] private static partial int DetachVirtualDisk(SafeFileHandle h, uint flags, uint provider);
    [LibraryImport("virtdisk.dll")] private static partial int GetVirtualDiskPhysicalPath(SafeFileHandle h, ref uint bytes, char* path);

    private static void Check(int error, string what) { if (error != 0) throw new IOException($"{what}: {Native.Error(error)}"); }

    private static void Make(string path, in CreateParameters p)
    {
        var e = CreateVirtualDisk(new StorageType { Device = 3, Vendor = new("EC984AEC-A0F9-47E9-901F-71415A66345B") }, path, 0, 0, 0, 0, p, 0, out var h);
        h.Dispose(); Check(e, "CreateVirtualDisk");
    }

    public static void Create(string path, ulong bytes, uint sector) => Make(path, new CreateParameters { Version = 2, Id = Guid.NewGuid(), Size = bytes, Sector = sector, Physical = sector });

    public static void Child(string path, string parent) { fixed (char* p = parent) Make(path, new CreateParameters { Version = 2, Id = Guid.NewGuid(), Parent = p }); }

    private static SafeFileHandle Open(string path, bool readOnly)
    {
        Check(OpenVirtualDisk(default, path, 0, 0, new OpenParameters { Version = 2, ReadOnly = readOnly ? 1 : 0 }, out var h), "OpenVirtualDisk"); return h;
    }

    public static int Attach(string path, bool readOnly)
    {
        FileNative.EnablePrivilege("SeManageVolumePrivilege");
        using var h = Open(path, readOnly);
        Check(AttachVirtualDisk(h, 0, 2u | 4u | (readOnly ? 1u : 0u), 0, new AttachParameters { Version = 1 }, 0), "AttachVirtualDisk");     // no letter; stays after this process
        var p = stackalloc char[300]; uint n = 600;
        Check(GetVirtualDiskPhysicalPath(h, ref n, p), "GetVirtualDiskPhysicalPath");
        return int.Parse(new string(p).AsSpan(@"\\.\PhysicalDrive".Length));
    }

    public static void Detach(string path) { using var h = Open(path, false); Check(DetachVirtualDisk(h, 0, 0), "DetachVirtualDisk"); }
}
