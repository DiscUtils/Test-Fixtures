using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using Microsoft.Win32.SafeHandles;

namespace LabFixtures.Storage;

/// <summary>
/// Creating and attaching .vhd/.vhdx files through virtdisk.dll (what diskpart "create vdisk" and Mount-DiskImage did). An attached
/// disk lives as long as the <see cref="VirtualDisk"/>: it is detached on dispose, and also when the process ends, so a builder that
/// dies leaves nothing attached.
/// </summary>
[SupportedOSPlatform("windows")]
public sealed unsafe partial class VirtualDisk : IDisposable
{
    private static readonly Guid VendorMicrosoft = new("EC984AEC-A0F9-47E9-901F-71415A66345B");
    private SafeFileHandle? _handle;

    private VirtualDisk(SafeFileHandle handle, string path, int diskNumber)
    {
        _handle = handle;
        Path = path;
        DiskNumber = diskNumber;
    }

    public string Path { get; }

    public int DiskNumber { get; }

    [StructLayout(LayoutKind.Sequential)]
    private struct StorageType
    {
        public uint DeviceId;
        public Guid VendorId;
    }

    // CREATE_VIRTUAL_DISK_PARAMETERS, version 2. The union after Version holds a ULONGLONG, so it starts at offset 8.
    [StructLayout(LayoutKind.Explicit, Size = 128)]
    private struct CreateParameters
    {
        [FieldOffset(0)] public int Version;
        [FieldOffset(8)] public Guid UniqueId;
        [FieldOffset(24)] public ulong MaximumSize;
        [FieldOffset(32)] public uint BlockSizeInBytes;
        [FieldOffset(36)] public uint SectorSizeInBytes;
        [FieldOffset(40)] public uint PhysicalSectorSizeInBytes;
        [FieldOffset(48)] public nint ParentPath;
        [FieldOffset(56)] public nint SourcePath;
        [FieldOffset(64)] public uint OpenFlags;
        [FieldOffset(68)] public StorageType ParentType;
        [FieldOffset(88)] public StorageType SourceType;
        [FieldOffset(108)] public Guid ResiliencyGuid;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct OpenParameters
    {
        public int Version;
        public int GetInfoOnly;
        public int ReadOnly;
        public Guid ResiliencyGuid;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct AttachParameters
    {
        public int Version;
        public uint Reserved;
    }

    [LibraryImport("virtdisk.dll", StringMarshalling = StringMarshalling.Utf16)]
    private static partial uint CreateVirtualDisk(in StorageType type, string path, uint access, nint securityDescriptor, uint flags,
        uint providerFlags, in CreateParameters parameters, nint overlapped, out SafeFileHandle handle);

    [LibraryImport("virtdisk.dll", StringMarshalling = StringMarshalling.Utf16)]
    private static partial uint OpenVirtualDisk(in StorageType type, string path, uint access, uint flags, in OpenParameters parameters, out SafeFileHandle handle);

    [LibraryImport("virtdisk.dll")]
    private static partial uint AttachVirtualDisk(SafeFileHandle handle, nint securityDescriptor, uint flags, uint providerFlags, in AttachParameters parameters, nint overlapped);

    [LibraryImport("virtdisk.dll")]
    private static partial uint DetachVirtualDisk(SafeFileHandle handle, uint flags, uint providerFlags);

    [LibraryImport("virtdisk.dll")]
    private static partial uint GetVirtualDiskPhysicalPath(SafeFileHandle handle, ref uint size, char* path);

    /// <summary>
    /// A new virtual disk of <paramref name="sizeMB"/>: a fixed .vhd (the cut-off scenarios copy it as a raw disk) or an expandable
    /// .vhdx (or .vhd, by extension). <paramref name="physicalSectorSize"/> 0 keeps the default (4096 for a .vhdx, 512 for a .vhd);
    /// Windows formats no cluster smaller than the physical sector. <paramref name="logicalSectorSize"/> 0 keeps the default (512);
    /// 4096 makes a 4K-native .vhdx (CREATE_VIRTUAL_DISK_PARAMETERS v2 SectorSizeInBytes).
    /// </summary>
    public static void Create(string path, long sizeMB, bool fixedSize, uint physicalSectorSize = 0, uint logicalSectorSize = 0)
    {
        var vhdx = path.EndsWith(".vhdx", StringComparison.OrdinalIgnoreCase);
        var type = new StorageType { DeviceId = vhdx ? 3u : 2u, VendorId = VendorMicrosoft };
        var parameters = new CreateParameters
        {
            Version = 2,
            UniqueId = Guid.NewGuid(),
            MaximumSize = (ulong)sizeMB * 1024 * 1024,
            SectorSizeInBytes = vhdx ? logicalSectorSize : 0,
            PhysicalSectorSizeInBytes = vhdx ? physicalSectorSize : 0,
        };
        var error = CreateVirtualDisk(type, path, 0, 0, fixedSize ? 1u : 0u, 0, parameters, 0, out var handle);
        handle.Dispose();
        if (error != 0)
        {
            throw new IOException($"CreateVirtualDisk failed for {path}: {error} ({Marshal.GetPInvokeErrorMessage((int)error)})");
        }
    }

    private static SafeFileHandle OpenDisk(string path)
    {
        var parameters = new OpenParameters { Version = 2 };
        var error = OpenVirtualDisk(default, path, 0, 0, parameters, out var handle);
        if (error != 0)
        {
            handle.Dispose();
            throw new IOException($"OpenVirtualDisk failed for {path}: {error} ({Marshal.GetPInvokeErrorMessage((int)error)})");
        }

        return handle;
    }

    /// <summary>Attaches the image read-write, with drive letters for the partitions it already has.</summary>
    public static VirtualDisk Attach(string path)
    {
        var handle = OpenDisk(path);
        try
        {
            var error = AttachVirtualDisk(handle, 0, 0, 0, new AttachParameters { Version = 1 }, 0);
            if (error != 0)
            {
                throw new IOException($"AttachVirtualDisk failed for {path}: {error} ({Marshal.GetPInvokeErrorMessage((int)error)})");
            }

            var buffer = stackalloc char[300];
            uint size = 600;
            error = GetVirtualDiskPhysicalPath(handle, ref size, buffer);
            if (error != 0)
            {
                throw new IOException($"GetVirtualDiskPhysicalPath failed for {path}: {error}");
            }

            // \\.\PhysicalDriveN
            var physical = new string(buffer);
            var digits = physical.Length;
            while (digits > 0 && char.IsAsciiDigit(physical[digits - 1]))
            {
                digits--;
            }

            return new VirtualDisk(handle, path, int.Parse(physical.AsSpan(digits), System.Globalization.CultureInfo.InvariantCulture));
        }
        catch
        {
            handle.Dispose();
            throw;
        }
    }

    /// <summary>Detaches an image that some other process left attached (a builder of the PowerShell era); false when it was not.</summary>
    public static bool TryDetach(string path)
    {
        try
        {
            using var handle = OpenDisk(path);
            return DetachVirtualDisk(handle, 0, 0) == 0;
        }
        catch (IOException)
        {
            return false;
        }
    }

    public void Dispose()
    {
        if (_handle is null)
        {
            return;
        }

        DetachVirtualDisk(_handle, 0, 0);
        _handle.Dispose();
        _handle = null;
    }
}
