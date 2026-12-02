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
