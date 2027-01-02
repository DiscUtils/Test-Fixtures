// vhdlab.exe: virtdisk calls inside the corpus machine.
//   vhdlab make STEPS.jsonl        writes disks; a line is ["op", args...]; "dir" starts a new recipe, and a failure skips to the next one
//   vhdlab read FILE RANGES ro|rw  attaches a disk without a drive letter and gives the sha256 or the error of each range ("offset length" a line)
//   vhdlab hold FILE STEPS.jsonl   attaches, runs its writes with a flush after each, prints "held" and waits, for a power cut
//   vhdlab pack OUT FOLDER | unpack IN FOLDER    files without their zero pages (pages.py has the same format)
using System.Buffers.Binary;
using System.ComponentModel;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.Win32.SafeHandles;

if (Environment.MachineName != "CORPUS2025") { Console.Error.WriteLine("only for the corpus machine"); return 3; }
try
{
    switch (args[0])
    {
        case "make": return Ops.Make(args[1]);
        case "read": Console.WriteLine(Ops.Read(args[1], args[2], args[3] == "rw").ToJsonString()); break;
        case "hold": Ops.Hold(args[1], args[2]); break;
        case "pack": Pages.Pack(args[1], args[2]); break;
        case "unpack": Pages.Unpack(args[1], args[2]); break;
        default: return 2;
    }
    Console.Out.Flush(); return 0;
}
catch (Exception e) { Console.WriteLine("ERROR " + e.Message); return 1; }

static class Pages
{
    const int Page = 4096;
    // per file: name length (i32), name, file length (i64), then pages (i64 offset, 4096 bytes) and offset -1; name length -1 at the end; all in one deflate stream
    public static void Pack(string outFile, string folder)
    {
        folder = Path.GetFullPath(folder);
        using var w = new BinaryWriter(new DeflateStream(File.Create(outFile), CompressionLevel.Optimal));
        var b = new byte[1 << 20];
        foreach (var f in Directory.GetFiles(folder, "*", SearchOption.AllDirectories).Order(StringComparer.Ordinal))
        {
            var n = Encoding.UTF8.GetBytes(Path.GetRelativePath(folder, f).Replace('\\', '/')); w.Write(n.Length); w.Write(n);
            using var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite); w.Write(s.Length); long at = 0;
            for (int got; (got = s.ReadAtLeast(b, b.Length, false)) > 0; at += got)
            {
                b.AsSpan(got).Clear();
                for (var i = 0; i < got; i += Page) if (b.AsSpan(i, Page).IndexOfAnyExcept((byte)0) >= 0) { w.Write(at + i); w.Write(b, i, Page); }
            }
            w.Write(-1L);
        }
        w.Write(-1);
    }
    public static void Unpack(string inFile, string folder)
    {
        using var r = new BinaryReader(new DeflateStream(File.OpenRead(inFile), CompressionMode.Decompress));
        for (int n; (n = r.ReadInt32()) >= 0;)
        {
            var f = Path.Combine(folder, Encoding.UTF8.GetString(r.ReadBytes(n)).Replace('/', '\\')); Directory.CreateDirectory(Path.GetDirectoryName(f));
            using var s = File.Create(f); var length = r.ReadInt64(); s.SetLength(length);
            for (long at; (at = r.ReadInt64()) >= 0;) { var p = r.ReadBytes(Page); s.Position = at; s.Write(p, 0, (int)Math.Min(Page, length - at)); }
        }
    }
}

static unsafe class Ops
{
    // stream 2 of the corpus's content generator (tools/corpus/common/content.py)
    static byte[] Content(string seed, string identity, long offset, int length)
    {
        var o = new byte[length]; var id = Encoding.UTF8.GetBytes(identity); long line = -1, block = -1; var text = new byte[64]; byte[] hash = null;
        for (var i = 0; i < length; i++)
        {
            var at = offset + i;
            if (at / 64 != line)
            {
                line = at / 64;
                if (line / 8 != block) { block = line / 8; hash = Encoding.ASCII.GetBytes(Convert.ToHexStringLower(SHA256.HashData([.. Encoding.UTF8.GetBytes(seed), 0, .. id, 0, .. Encoding.ASCII.GetBytes(block.ToString())]))[..8]); }
                text.AsSpan().Fill((byte)' '); Encoding.ASCII.GetBytes((line * 64).ToString("x16")).CopyTo(text, 0); hash.CopyTo(text, 17);
                id.AsSpan(0, Math.Min(id.Length, 37)).CopyTo(text.AsSpan(26)); text[63] = (byte)'\n';
            }
            o[i] = text[at % 64];
        }
        return o;
    }

    static VHandle Attach(string file, bool rw, out SafeFileHandle disk)
    {
        var d = Vd.Open(file, rw ? 0x003F0000u : 0x000D0000u, rw ? 1u : 0u);
        Vd.Check(Vd.Attach(d, rw ? 2u : 3u), "attach");       // no drive letter
        var path = Vd.PhysicalPath(d);
        for (var i = 0; ; i++) { try { disk = Disk.Open(path, rw ? 0xC0000000 : 0x80000000); break; } catch (IOException) when (i < 20) { Thread.Sleep(250); } }
        if (rw) Disk.Online(disk);
        return d;
    }

    static void Write(SafeFileHandle h, JsonArray s, int from)
    {
        // ["write", (file,) offset, length, seed, identity], ["zero", ...offset, length], ["every", ...offset, step, size, count, seed, identity], ["bytes", ...offset, source file]
        long N(int i) => s[from + i].GetValue<long>(); string T(int i) => s[from + i].GetValue<string>();
        void Run(long at, long length, Func<long, int, byte[]> what) { for (long i = 0; i < length; i += 1 << 20) { var n = (int)Math.Min(1 << 20, length - i); Disk.WriteAt(h, at + i, what(at + i, n)); } }
        switch (s[0].GetValue<string>())
        {
            case "write": Run(N(0), N(1), (o, n) => Content(T(2), T(3), o, n)); break;
            case "zero": Run(N(0), N(1), (o, n) => new byte[n]); break;
            case "every": for (long i = 0; i < N(3); i++) Run(N(0) + i * N(1), N(2), (o, n) => Content(T(4), T(5), o, n)); break;
            case "bytes": var b = File.ReadAllBytes(T(1)); Run(N(0), b.Length, (o, n) => b.AsSpan((int)(o - N(0)), n).ToArray()); break;
            default: throw new ArgumentException(s.ToJsonString());
        }
    }

    public static int Make(string steps)
    {
        var failed = false; var bad = 0; var start = Environment.CurrentDirectory;
        foreach (var line in File.ReadLines(steps))
        {
            var s = JsonNode.Parse(line).AsArray(); string T(int i) => s[i].GetValue<string>(); long N(int i) => s.Count > i ? s[i].GetValue<long>() : 0;
            if (T(0) == "dir") { var d = Path.Combine(start, T(1)); Directory.CreateDirectory(d); Environment.CurrentDirectory = d; failed = false; continue; }
            if (failed) continue;
            try
            {
                switch (T(0))
                {
                    case "create": Vd.Create(T(1), (ulong)N(2), (uint)N(3), (uint)N(4), (uint)N(5), N(6) == 1, null); break;     // file size block sector physical fixed
                    case "child": Vd.Create(T(1), 0, (uint)N(3), 0, (uint)N(4), false, Path.GetFullPath(T(2))); break;           // file parent block physical
                    case "resize": Vd.Resize(T(1), (ulong)N(2), (uint)N(3)); break;                                              // file size unsafe
                    case "mkdir": Directory.CreateDirectory(T(1)); break;
                    case "move": Retry(() => { if (Directory.Exists(T(1))) Directory.Move(T(1), T(2)); else File.Move(T(1), T(2)); }); break;
                    case "copy": Retry(() => File.Copy(T(1), T(2))); break;
                    case "delete": Retry(() => File.Delete(T(1))); break;
                    default:
                        using (var d = Attach(Path.GetFullPath(T(1)), true, out var h)) { using (h) { Write(h, s, 2); Disk.Flush(h); } Vd.Check(Vd.Detach(d), "detach"); }
                        break;
                }
            }
            catch (Exception e) { failed = true; bad++; Console.WriteLine($"FAILED {Path.GetRelativePath(start, Environment.CurrentDirectory)} {line}: {e.Message}"); }
        }
        Console.WriteLine($"done, {bad} failed"); return 0;
    }
    static void Retry(Action a) { for (var i = 0; ; i++) { try { a(); return; } catch (IOException) when (i < 40) { Thread.Sleep(250); } } }

    public static void Hold(string file, string steps)
    {
        var d = Attach(Path.GetFullPath(file), true, out var h);
        foreach (var line in File.ReadLines(steps)) { Write(h, JsonNode.Parse(line).AsArray(), 1); Disk.Flush(h); }
        Console.WriteLine("held " + file); Console.Out.Flush(); Thread.Sleep(Timeout.Infinite); GC.KeepAlive(d);
    }

    static string Sha(string f) { for (var i = 0; ; i++) { try { using var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete); return s.Length > 1L << 30 ? $"length {s.Length}" : Convert.ToHexStringLower(SHA256.HashData(s)); } catch (IOException) when (i < 40) { Thread.Sleep(250); } } }

    public static JsonObject Read(string file, string ranges, bool rw)
    {
        file = Path.GetFullPath(file); var o = new JsonObject { ["mode"] = rw ? "rw" : "ro" };
        var folder = Path.GetDirectoryName(file); var before = Directory.GetFiles(folder, "*.vhd*", SearchOption.AllDirectories).ToDictionary(f => f, Sha);
        var rc = Vd.TryOpen(file, rw ? 0x003F0000u : 0x000D0000u, rw ? 1u : 0u, out var d); o["open"] = Vd.Result(rc);
        if (rc == 0) using (d)
        {
            o["info"] = Vd.Info(d); var a = Vd.Attach(d, rw ? 2u : 3u); o["attach"] = Vd.Result(a);
            if (a == 0)
            {
                try
                {
                    SafeFileHandle h = null; var path = Vd.PhysicalPath(d);
                    for (var i = 0; ; i++) { try { h = Disk.Open(path, 0x80000000); break; } catch (IOException) when (i < 20) { Thread.Sleep(250); } }
                    using (h)
                    {
                        var sector = Disk.Sector(h); o["bytes"] = Disk.Length(h); o["sector"] = sector; var all = new JsonArray();
                        var chunk = 1 << 20; var p = (byte*)NativeMemory.AlignedAlloc((nuint)chunk, 4096);
                        foreach (var line in File.ReadLines(ranges))
                        {
                            var w = line.Split(' '); long at = long.Parse(w[0]), n = long.Parse(w[1]), bad = 0; int first = 0; using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
                            for (long i = 0; i < n; i += chunk)
                            {
                                var m = (int)Math.Min(chunk, n - i);
                                if (Disk.ReadAt(h, at + i, p, m, out var got, out var err) && got == m) { hash.AppendData(new ReadOnlySpan<byte>(p, m)); continue; }
                                if (first == 0) first = err;
                                for (var k = 0; k < m; k += sector) if (!(Disk.ReadAt(h, at + i + k, p + k, sector, out var g, out _) && g == sector)) bad++;
                            }
                            all.Add((JsonNode)(first == 0 ? Convert.ToHexStringLower(hash.GetHashAndReset()) : new JsonObject { ["win32"] = first, ["text"] = new Win32Exception(first).Message, ["sectors"] = bad, ["of"] = n / sector }));
                        }
                        NativeMemory.AlignedFree(p); o["ranges"] = all;
                    }
                }
                catch (Exception e) { o["fault"] = e.Message; }
                o["detach"] = Vd.Result(Vd.Detach(d));
            }
        }
        o["changed"] = new JsonArray(before.Where(f => Sha(f.Key) != f.Value).Select(f => (JsonNode)Path.GetRelativePath(folder, f.Key)).ToArray());
        return o;
    }
}

static unsafe class Disk
{
    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern SafeFileHandle CreateFileW(string n, uint access, uint share, nint sa, uint disp, uint flags, nint t);
    [DllImport("kernel32", SetLastError = true)] static extern bool DeviceIoControl(SafeFileHandle h, uint code, byte* i, int ni, byte* o, int no, out int ret, nint ov);
    [DllImport("kernel32", SetLastError = true)] static extern bool ReadFile(SafeFileHandle h, byte* b, int n, out int got, NativeOverlapped* ov);
    [DllImport("kernel32", SetLastError = true)] static extern bool WriteFile(SafeFileHandle h, byte* b, int n, out int got, NativeOverlapped* ov);
    [DllImport("kernel32", SetLastError = true)] static extern bool FlushFileBuffers(SafeFileHandle h);
    static IOException Fail(string what) { var e = Marshal.GetLastPInvokeError(); return new IOException($"{what}: {e} {new Win32Exception(e).Message}"); }
    public static SafeFileHandle Open(string p, uint access) { var h = CreateFileW(p, access, 3, 0, 3, 0x20000000, 0); return h.IsInvalid ? throw Fail("open " + p) : h; }
    public static void Online(SafeFileHandle h)
    {
        var b = stackalloc byte[40]; new Span<byte>(b, 40).Clear(); *(int*)b = 40; *(ulong*)(b + 8) = 0; *(ulong*)(b + 16) = 3;     // clear offline and read-only
        if (!DeviceIoControl(h, 0x7C0F4, b, 40, null, 0, out _, 0)) throw Fail("set disk attributes");
    }
    public static int Sector(SafeFileHandle h) { var b = stackalloc byte[256]; if (!DeviceIoControl(h, 0x700A0, null, 0, b, 256, out _, 0)) throw Fail("geometry"); return *(int*)(b + 20); }
    public static long Length(SafeFileHandle h) { long v; if (!DeviceIoControl(h, 0x7405C, null, 0, (byte*)&v, 8, out _, 0)) throw Fail("length"); return v; }
    public static bool ReadAt(SafeFileHandle h, long at, byte* b, int n, out int got, out int err)
    {
        var ov = new NativeOverlapped { OffsetLow = (int)at, OffsetHigh = (int)(at >> 32) };
        var ok = ReadFile(h, b, n, out got, &ov); err = ok ? 0 : Marshal.GetLastPInvokeError(); return ok;
    }
    public static void WriteAt(SafeFileHandle h, long at, byte[] data)
    {
        var p = (byte*)NativeMemory.AlignedAlloc((nuint)data.Length, 4096); data.CopyTo(new Span<byte>(p, data.Length));
        var ov = new NativeOverlapped { OffsetLow = (int)at, OffsetHigh = (int)(at >> 32) };
        if (!WriteFile(h, p, data.Length, out var n, &ov) || n != data.Length) throw Fail($"write at {at}");
        NativeMemory.AlignedFree(p);
    }
    public static void Flush(SafeFileHandle h) { if (!FlushFileBuffers(h)) throw Fail("flush"); }
}

sealed class VHandle : SafeHandle
{
    public VHandle() : base(0, true) { }
    public override bool IsInvalid => handle == 0 || handle == -1;
    [DllImport("kernel32")] static extern bool CloseHandle(nint h);
    protected override bool ReleaseHandle() => CloseHandle(handle);
}

static unsafe class Vd
{
    [StructLayout(LayoutKind.Sequential)] struct StorageType { public uint Device; public Guid Vendor; }
    [DllImport("virtdisk", CharSet = CharSet.Unicode)] static extern int OpenVirtualDisk(StorageType* t, string path, uint access, uint flags, uint* p, out VHandle h);
    [DllImport("virtdisk", CharSet = CharSet.Unicode)] static extern int CreateVirtualDisk(StorageType* t, string path, uint access, nint sd, uint flags, uint providerFlags, byte* p, nint ov, out VHandle h);
    [DllImport("virtdisk")] static extern int AttachVirtualDisk(VHandle h, nint sd, uint flags, uint providerFlags, nint p, nint ov);
    [DllImport("virtdisk")] static extern int DetachVirtualDisk(VHandle h, uint flags, uint providerFlags);
    [DllImport("virtdisk", CharSet = CharSet.Unicode)] static extern int GetVirtualDiskPhysicalPath(VHandle h, ref int size, char* path);
    [DllImport("virtdisk")] static extern int GetVirtualDiskInformation(VHandle h, ref int size, byte* info, out int used);
    [DllImport("virtdisk")] static extern int ResizeVirtualDisk(VHandle h, uint flags, byte* p, nint ov);

    public static void Check(int rc, string what) { if (rc != 0) throw new IOException($"{what}: {rc} {new Win32Exception(rc).Message}"); }
    public static JsonNode Result(int rc) => rc == 0 ? "ok" : new JsonObject { ["win32"] = rc, ["hex"] = $"0x{rc:X8}", ["text"] = new Win32Exception(rc).Message };

    public static int TryOpen(string file, uint access, uint depth, out VHandle h)
    {
        var t = new StorageType(); var p = stackalloc uint[2] { 1, depth };
        return OpenVirtualDisk(&t, file, access, 0, p, out h);
    }
    public static VHandle Open(string file, uint access, uint depth) { Check(TryOpen(Path.GetFullPath(file), access, depth, out var h), "open " + file); return h; }
    public static int Attach(VHandle h, uint flags) => AttachVirtualDisk(h, 0, flags, 0, 0, 0);
    public static int Detach(VHandle h) => DetachVirtualDisk(h, 0, 0);
    public static string PhysicalPath(VHandle h) { var p = stackalloc char[260]; var n = 520; Check(GetVirtualDiskPhysicalPath(h, ref n, p), "physical path"); return new string(p); }

    public static void Create(string file, ulong size, uint block, uint sector, uint physical, bool fix, string parent)
    {
        file = Path.GetFullPath(file);
        var x = file.EndsWith(".vhdx", StringComparison.OrdinalIgnoreCase);
        var t = new StorageType { Device = x ? 3u : 2u, Vendor = new Guid("EC984AEC-A0F9-47e9-901F-71415A66345B") };
        var p = stackalloc byte[136]; new Span<byte>(p, 136).Clear();
        *(int*)p = 2; *(ulong*)(p + 24) = size; *(uint*)(p + 32) = block; *(uint*)(p + 36) = sector; *(uint*)(p + 40) = physical;
        fixed (char* pp = parent)
        {
            *(char**)(p + 48) = pp;
            Check(CreateVirtualDisk(&t, file, 0, 0, fix ? 1u : 0u, 0, p, 0, out var h), "create " + file);
            h.Dispose();
        }
    }

    public static void Resize(string file, ulong size, uint flags)
    {
        using var h = Open(file, 0x003F0000, 1);
        var p = stackalloc byte[16]; new Span<byte>(p, 16).Clear(); *(int*)p = 1; *(ulong*)(p + 8) = size;
        Check(ResizeVirtualDisk(h, flags, p, 0), "resize");
    }

    public static JsonObject Info(VHandle h)
    {
        var o = new JsonObject();
        var b = stackalloc byte[4096];
        foreach (var (v, name) in new[] { (1, "size"), (2, "identifier"), (6, "storage_type"), (7, "subtype"), (9, "physical_disk"), (3, "parent_location"), (4, "parent_identifier"), (5, "parent_timestamp") })
        {
            new Span<byte>(b, 4096).Clear(); *(int*)b = v; var n = 4096;
            var rc = GetVirtualDiskInformation(h, ref n, b, out var used);
            if (rc != 0) { if (v <= 9 && v != 3 && v != 4 && v != 5) o[name] = Result(rc); continue; }
            var d = b + 8;
            o[name] = v switch
            {
                1 => new JsonObject { ["virtual"] = *(long*)d, ["physical"] = *(long*)(d + 8), ["block"] = *(uint*)(d + 16), ["sector"] = *(uint*)(d + 20) },
                2 or 4 => new Guid(new ReadOnlySpan<byte>(d, 16)).ToString(),
                6 => *(uint*)d,
                7 => *(uint*)d,
                9 => new JsonObject { ["logical"] = *(uint*)d, ["physical"] = *(uint*)(d + 4) },
                3 => new JsonObject { ["resolved"] = *(int*)d != 0, ["paths"] = Encoding.Unicode.GetString(d + 4, Math.Max(0, used - 12)).Trim('\0').Replace('\0', '|') },
                _ => (JsonNode)(*(uint*)d),
            };
        }
        return o;
    }
}
