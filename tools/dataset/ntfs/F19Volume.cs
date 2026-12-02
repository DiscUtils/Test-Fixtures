// Called from elevated PowerShell. All volume control requests here are read-only.
using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class F19Volume
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafeFileHandle CreateFile(string path, uint access, uint share,
        IntPtr security, uint creation, uint flags, IntPtr template);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool DeviceIoControl(SafeFileHandle h, uint code, IntPtr input,
        int inputLength, [Out] byte[] output, int capacity, out int used, IntPtr overlapped);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetFileTime(SafeFileHandle h, IntPtr created, IntPtr accessed, ref long written);

    private static SafeFileHandle Open(string path, uint access)
    {
        var handle = CreateFile(path, access, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero);
        if (handle.IsInvalid) throw new Win32Exception(Marshal.GetLastWin32Error());
        return handle;
    }

    private static byte[] Query(string drive, uint code, int minimum)
    {
        using (var handle = Open(@"\\.\" + drive, 0x80000000))
        {
            var bytes = new byte[128];
            int used;
            if (!DeviceIoControl(handle, code, IntPtr.Zero, 0, bytes, bytes.Length, out used, IntPtr.Zero))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            if (used < minimum) throw new InvalidDataException("Short NTFS volume control response.");
            return bytes;
        }
    }

    public static byte[] Geometry(string drive) { return Query(drive, 0x90064, 96); } // FSCTL_GET_NTFS_VOLUME_DATA
    public static uint DirtyFlags(string drive) { return BitConverter.ToUInt32(Query(drive, 0x90078, 4), 0); }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool DeviceIoControl(SafeFileHandle h, uint code, ref long ordinal,
        int inputLength, [Out] byte[] output, int capacity, out int used, IntPtr overlapped);

    public sealed class LiveRecord
    {
        public long Slot { get; set; }
        public ushort Sequence { get; set; }
        public string BaseReference { get; set; }
    }

    // FSCTL_GET_NTFS_FILE_RECORD returns the nearest in-use ordinal <= the request.
    public static LiveRecord[] LiveLowRecords(string drive)
    {
        var records = new System.Collections.Generic.List<LiveRecord>();
        const int size = 1024; // The pressure stage first verifies this geometry.
        using (var handle = Open(@"\\.\" + drive, 0x80000000))
        {
            for (long ordinal = 23; ordinal >= 12; )
            {
                var response = new byte[size + 16];
                int used;
                if (!DeviceIoControl(handle, 0x90068, ref ordinal, 8, response, response.Length, out used, IntPtr.Zero))
                    throw new Win32Exception(Marshal.GetLastWin32Error());
                const int start = 12;
                long slot = BitConverter.ToInt64(response, 0) & 0x0000ffffffffffffL;
                if (used < start + size || BitConverter.ToInt32(response, 8) != size ||
                    slot > ordinal || BitConverter.ToUInt32(response, start) != 0x454c4946 ||
                    (BitConverter.ToUInt16(response, start + 22) & 1) == 0 ||
                    BitConverter.ToUInt32(response, start + 44) != slot)
                    throw new InvalidDataException("Unexpected live NTFS FILE record response.");
                if (slot < 12) break;
                records.Add(new LiveRecord { Slot = slot, Sequence = BitConverter.ToUInt16(response, start + 16),
                    BaseReference = BitConverter.ToUInt64(response, start + 32).ToString("X16") });
                ordinal = slot - 1;
            }
        }
        return records.ToArray();
    }

    // FileStandardInfo.AllocationSize. The pressure file is uncompressed and nonsparse.
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetFileInformationByHandleEx(SafeFileHandle h, int kind,
        [Out] byte[] output, uint length);

    public static long AllocationSize(string path)
    {
        using (var h = Open(path, 0x80))
        {
            var info = new byte[24];
            if (!GetFileInformationByHandleEx(h, 1, info, (uint)info.Length))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return BitConverter.ToInt64(info, 0);
        }
    }

    public static void SetRootTime(string root, DateTime utc)
    {
        using (var handle = Open(root, 0x100)) // FILE_WRITE_ATTRIBUTES, directory handle
        {
            long time = utc.ToFileTimeUtc();
            if (!SetFileTime(handle, IntPtr.Zero, IntPtr.Zero, ref time))
                throw new Win32Exception(Marshal.GetLastWin32Error());
        }
    }
}
