using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using LabFixtures.Native;
using Microsoft.Win32.SafeHandles;

namespace Corpus.Refs;

/// <summary>
/// The steps of a job file on the mounted volume, one per line (../../SKILL.md, "The job language"). scripts/jobmodel.py works out from the
/// same file what must be on the volume, so a step is added in both. Contents are the corpus' generator's (tools/corpus/common/content.py).
/// </summary>
internal sealed unsafe class Job(string letter, string seed)
{
    private readonly string _root = $@"\\?\{letter}\";

    public int Run(string file, int part)
    {
        foreach (var p in new[] { "SeBackupPrivilege", "SeRestorePrivilege", "SeSecurityPrivilege", "SeManageVolumePrivilege", "SeTakeOwnershipPrivilege" }) FileNative.EnablePrivilege(p);
        var n = 0; var now = 1;
        foreach (var line in File.ReadAllLines(file))
        {
            n++;
            if (line.Trim() == "---") { now = 2; continue; }
            if (line.TrimStart() is "" or ['#', ..] || part != 0 && part != now) continue;
            var w = Split(line); var may = w[0] == "may"; if (may) w.RemoveAt(0);
            try { var said = Step([.. w]); Console.WriteLine($"{n} ok{(said is null ? "" : " " + said)}"); }
            catch (Exception e) { Console.WriteLine($"{n} FAILED {e.GetBaseException().Message.Trim()}: {line}"); if (!may) return 1; }
        }
        Console.WriteLine("job done"); return 0;
    }

    /// <summary>Words, apart by blanks or in double quotes; \uXXXX is one UTF-16 unit, \\ and \" stand for themselves.</summary>
    private static List<string> Split(string s)
    {
        var r = new List<string>(); var b = new StringBuilder(); bool q = false, any = false;
        for (var i = 0; i < s.Length; i++)
        {
            if (s[i] == '\\' && i + 5 < s.Length && s[i + 1] == 'u') { b.Append((char)Convert.ToUInt16(s.Substring(i + 2, 4), 16)); i += 5; any = true; }
            else if (s[i] == '\\' && i + 1 < s.Length && s[i + 1] is '\\' or '"') { b.Append(s[++i]); any = true; }
            else if (s[i] == '"') { q = !q; any = true; }
            else if (s[i] is ' ' or '\t' && !q) { if (any) r.Add(b.ToString()); b.Clear(); any = false; }
            else { b.Append(s[i]); any = true; }
        }
        if (any) r.Add(b.ToString());
        return r;
    }

    /// <summary>A name may be written PART*N: the part N times.</summary>
    private string P(string p)
    {
        var s = p.LastIndexOf('*');
        if (s > 0 && int.TryParse(p.AsSpan(s + 1), out var n)) { var d = p.LastIndexOf('/', s) + 1; p = p[..d] + string.Concat(Enumerable.Repeat(p[d..s], n)); }
        return _root + p.TrimStart('/').Replace('/', '\\');
    }
    private static long N(string s) => s switch
    {
        [.. var a, 'K'] => N(a) << 10, [.. var a, 'M'] => N(a) << 20, [.. var a, 'G'] => N(a) << 30,
        ['0', 'x', .. var h] => long.Parse(h, NumberStyles.HexNumber), _ => long.Parse(s, CultureInfo.InvariantCulture),
    };
    private static byte[] Hex(string s) { var i = s.IndexOf('*'); return i < 0 ? Convert.FromHexString(s) : [.. Enumerable.Repeat(Convert.ToByte(s[..i], 16), (int)N(s[(i + 1)..]))]; }

    private byte[] Content(int stream, string identity, long offset, long length)
    {
        var size = stream == 1 ? 32 : 64; long first = offset / size, last = (offset + length + size - 1) / size;
        var all = new byte[(last - first) * size]; var key = Encoding.UTF8.GetBytes((stream == 1 ? "corpus-content/1\0" : "") + seed + "\0" + identity + "\0");
        byte[] Sha(long k) => SHA256.HashData([.. key, .. Encoding.ASCII.GetBytes(k.ToString(CultureInfo.InvariantCulture))]);
        var id = Encoding.UTF8.GetBytes(identity); var block = -1L; var mark = Array.Empty<byte>();
        for (var k = first; k < last; k++)
        {
            var o = all.AsSpan((int)((k - first) * size), size);
            if (stream == 1) { Sha(k).CopyTo(o); continue; }
            if (k / 8 != block) { block = k / 8; mark = Encoding.ASCII.GetBytes(" " + Convert.ToHexStringLower(Sha(block), 0, 4) + " "); }
            o.Fill((byte)' '); Encoding.ASCII.GetBytes((k * 64).ToString("x16"), o); mark.CopyTo(o[16..]); id.AsSpan(0, Math.Min(id.Length, 37)).CopyTo(o[26..]); o[63] = 10;
        }
        return all[(int)(offset - first * size)..(int)(offset - first * size + length)];
    }

    private static SafeFileHandle Open(string path, uint access, uint disposition = 3, uint flags = 0)
    {
        var h = Win32.CreateFile(path, access | 0x100000, 7, 0, disposition, 0x02200000 | flags, 0);
        return h.IsInvalid ? throw new IOException($"open: {Native.Error(Marshal.GetLastPInvokeError())}") : h;
    }
    private static void Write(string path, long at, byte[] b, uint flags = 0)
    {
        using var h = Open(path, 0xC0000000, 4, flags);
        for (var o = 0; o < b.Length; o += 1 << 20) RandomAccess.Write(h, b.AsSpan(o, Math.Min(1 << 20, b.Length - o)), at + o);
    }
    private static void Info(string path, int cls, long value) { using var h = Open(path, 0xC0000000, 4); long v = value; if (!Native.SetFileInformationByHandle(h, cls, &v, 8)) throw new IOException("set: " + Native.Error(Marshal.GetLastPInvokeError())); }
    private static byte[] Control(string path, uint code, byte[]? input, int output, string what, uint access = 0xC0000000) { using var h = Open(path, access); return FileNative.Control(h, code, input, output, what); }
    private void Flush(string path) { using var h = Open(path, 0x40000000); if (!Win32.FlushFileBuffers(h)) throw new IOException("flush: " + Native.Error(Marshal.GetLastPInvokeError())); }
    private static string Run(string program, string arguments)
    {
        using var p = Process.Start(new ProcessStartInfo(program, arguments) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false, CreateNoWindow = true })!;
        var e = p.StandardError.ReadToEndAsync(); var o = p.StandardOutput.ReadToEnd() + e.Result; p.WaitForExit();
        o = string.Join(" / ", o.Split('\n', '\r').Select(x => x.Trim()).Where(x => x != ""));
        return p.ExitCode == 0 ? o : throw new IOException($"{program} ended with {p.ExitCode}: {o}");
    }

    private string? Step(string[] a)
    {
        string A(int i) => i < a.Length ? a[i] : throw new IOException("a word is missing");
        switch (a[0])
        {
            case "mkdir": Directory.CreateDirectory(P(A(1))); return null;
            case "put": case "put1":        // FILE OFFSET LENGTH [IDENTITY [OFFSET IN THE CONTENT]]
                { long at = N(A(2)), n = N(A(3)); var from = a.Length > 5 ? N(a[5]) : at; for (long o = 0; o < n || o == 0; o += 4 << 20) Write(P(A(1)), at + o, Content(a[0] == "put1" ? 1 : 2, a.Length > 4 ? a[4] : A(1), from + o, Math.Min(4 << 20, n - o))); return null; }
            case "zeros": { var n = N(A(2)); var z = new byte[16 << 20]; for (long o = 0; o < n; o += z.Length) Write(P(A(1)), o, z); return null; }       // FILE LENGTH, of 16 MiB pieces: takes room and leaves the image small
            case "text": Write(P(A(1)), 0, Encoding.UTF8.GetBytes(A(2))); return null;
            case "many": { var n = N(A(2)); for (var i = 1; i <= n; i++) Write(P(A(1)) + "\\" + A(3) + i + (a.Length > 4 ? a[4] : ""), 0, Encoding.ASCII.GetBytes(i.ToString(CultureInfo.InvariantCulture))); return null; }
            case "streams": { var n = N(A(2)); for (var i = 1; i <= n; i++) Write(P(A(1)) + ":" + A(3) + i, 0, Content(2, $"{A(1)}:{A(3)}{i}", 0, N(A(4)))); return null; }       // FILE N PREFIX LENGTH
            case "opens":                   // NAME FILE: the name, written in another case, leads to the file
                { using var h = Open(P(A(1)), 0x80); using var g = Open(P(A(2)), 0x80); long[] x = new long[3], y = new long[3]; if (!Win32.GetFileInformationByHandleEx(h, 18, x, 24) || !Win32.GetFileInformationByHandleEx(g, 18, y, 24) || !x.AsSpan().SequenceEqual(y)) throw new IOException("another file"); return null; }
            case "compress":                // FORMAT UNIT FILE MIB: passes until that much data is compressed, FILE rewritten in between (it stays hot)
                for (var k = 1; ; k++)
                {
                    Run("refsutil.exe", $"compression {letter} /c /f {A(1)} /cs {N(A(2))}"); Thread.Sleep(8000); var q = Run("refsutil.exe", $"compression {letter} /q");
                    Write(P(A(3)), 0, Content(2, A(3) + "#" + k, 0, 16 << 20)); FileNative.FlushVolume(letter[0]);
                    var z = q.Split(" / ").FirstOrDefault(x => x.Contains("ncompressed size", StringComparison.Ordinal))?.Split(':')[^1].Trim() ?? "0B";      // such as 64MB or 1.2GB
                    var size = double.Parse(z.TrimEnd('B', 'K', 'M', 'G'), CultureInfo.InvariantCulture) * (z.EndsWith("GB", StringComparison.Ordinal) ? 1024 : z.EndsWith("MB", StringComparison.Ordinal) ? 1 : 0);
                    if (size >= N(A(4))) return $"{k} passes; {q}";
                    if (k == 15) throw new IOException("not enough was compressed: " + q);
                }
            case "hot":                     // FILE SECONDS: 16 MiB written again and again
                { var t = Stopwatch.StartNew(); for (var k = 1; t.Elapsed.TotalSeconds < N(A(2)); k++) { Write(P(A(1)), 0, Content(2, A(1) + "#h" + k, 0, 16 << 20)); FileNative.FlushVolume(letter[0]); Thread.Sleep(3000); } return null; }
            case "folders": { var n = N(A(2)); for (var i = 1; i <= n; i++) Directory.CreateDirectory(P(A(1)) + "\\" + A(3) + i); return null; }
            case "unmany": for (var i = N(A(4)); i <= N(A(5)); i += N(A(6))) File.Delete(P(A(1)) + "\\" + A(2) + i + A(3)); return null;       // DIR PREFIX SUFFIX FROM TO STEP
            case "delete": { var p = P(A(1)); if (Directory.Exists(p)) Directory.Delete(p); else { using var h = Open(p, 0x10000, 3, 0x04000000); } return null; }
            case "move": { string p = P(A(1)), q = P(A(2)); if (Directory.Exists(p)) Directory.Move(p, q); else File.Move(p, q); return null; }
            case "link": if (!Win32.CreateHardLink(P(A(1)), P(A(2)), 0)) throw new IOException("link: " + Native.Error(Marshal.GetLastPInvokeError())); return null;
            case "links": { var n = N(A(2)); var z = a.Length > 5 ? a[5] : ""; for (var i = 1; i <= n; i++) if (!Win32.CreateHardLink(P(A(1)) + "\\" + A(3) + i + z, P(A(4)) + "\\" + A(3) + i + z, 0)) throw new IOException($"link {i}: " + Native.Error(Marshal.GetLastPInvokeError())); return null; }     // FOLDER N PREFIX FROM [SUFFIX]: a second name in FOLDER for each file that `many` made in FROM
            case "size": Info(P(A(1)), 6, N(A(2))); return null;
            case "alloc": Info(P(A(1)), 5, N(A(2))); return null;
            case "sparse": { using (Open(P(A(1)), 0xC0000000, 4)) { } Control(P(A(1)), 0x900C4, null, 0, "sparse"); return null; }
            case "zero": Control(P(A(1)), 0x980C8, [.. BitConverter.GetBytes(N(A(2))), .. BitConverter.GetBytes(N(A(3)))], 0, "zero"); return null;
            case "clone":                   // SOURCE TARGET FROM TO LENGTH
                {
                    using var s = Open(P(A(1)), 0x80000000); var x = new long[] { s.DangerousGetHandle(), N(A(3)), N(A(4)), N(A(5)) };
                    Control(P(A(2)), 0x98344, MemoryMarshal.AsBytes(x.AsSpan()).ToArray(), 0, "clone"); return null;
                }
            case "weave":                   // FILE FILE ROUNDS CHUNK
                { long c = N(A(4)); for (var i = 0; i < N(A(3)); i++) foreach (var f in new[] { A(1), A(2) }) Write(P(f), i * c, Content(2, f, i * c, c), 0x80000000); return null; }
            case "comb":                    // FILE ROUNDS CHUNK STEP: a sparse file with CHUNK bytes at every STEP
                { Step(["sparse", A(1)]); long c = N(A(3)), t = N(A(4)); for (var i = 0; i < N(A(2)); i++) Write(P(A(1)), i * t, Content(2, A(1), i * t, c)); return null; }
            case "snapshot": return Run("refsutil.exe", $"streamsnapshot /c {A(2)} \"{letter}\\{A(1).TrimStart('/').Replace('/', '\\')}\"");
            case "integrity":               // FILE on|off [noenforce]: noenforce lets Windows read on over a wrong checksum
                if (a.Length > 3) { if (A(3) != "noenforce") throw new IOException("no such word: " + A(3)); Control(P(A(1)), 0x9C280, [2, 0, 0, 0, 1, 0, 0, 0], 0, "integrity"); } else FileNative.SetIntegrity(P(A(1)), A(2) == "on");
                return null;
            case "attr":                    // FILE BITS: the attribute word, such as 0x27; the times stay
                { using var h = Open(P(A(1)), 0x180); var x = new long[5]; x[4] = N(A(2)); fixed (long* p = x) if (!Native.SetFileInformationByHandle(h, 0, p, 40)) throw new IOException("attr: " + Native.Error(Marshal.GetLastPInvokeError())); return null; }
            case "ea": FileNative.SetEa(P(A(1)), A(2), (byte)(a.Contains("need") ? 0x80 : 0), Hex(A(3))); return null;
            case "times":                   // FILE CREATED ACCESSED WRITTEN CHANGED, FILETIME values
                { using var h = Open(P(A(1)), 0x180); var x = new long[5]; for (var i = 0; i < 4; i++) x[i] = N(A(2 + i)); fixed (long* p = x) if (!Native.SetFileInformationByHandle(h, 0, p, 40)) throw new IOException("times: " + Native.Error(Marshal.GetLastPInvokeError())); return null; }
            case "sddl" when A(2).Contains("NO_ACCESS_CONTROL", StringComparison.Ordinal): Native.SetSecurity(P(A(1)), A(2)); return null;     // .NET would write a list for everyone instead of none
            case "sddl": { var p = P(A(1)); var i = new FileInfo(p); var s = new FileSecurity(); s.SetSecurityDescriptorSddlForm(A(2), AccessControlSections.Owner | AccessControlSections.Group | AccessControlSections.Access); i.SetAccessControl(s); return null; }
            case "symlink": if (a.Length > 3) Directory.CreateSymbolicLink(P(A(1)), A(2)); else File.CreateSymbolicLink(P(A(1)), A(2)); return null;
            case "junction":                // FOLDER TARGET: the target as Windows stores it, with \??\ in front; the printed name is without
                {
                    Directory.CreateDirectory(P(A(1))); byte[] t = Encoding.Unicode.GetBytes(@"\??\" + A(2)), q = Encoding.Unicode.GetBytes(a.Length > 3 ? "" : A(2));
                    byte[] d = [.. S(0), .. S(t.Length), .. S(t.Length + 2), .. S(q.Length), .. t, 0, 0, .. q, 0, 0]; static byte[] S(int v) => BitConverter.GetBytes((ushort)v);
                    Control(P(A(1)), 0x900A4, [.. BitConverter.GetBytes(0xA0000003), .. BitConverter.GetBytes(d.Length), .. d], 0, "junction"); return null;
                }
            case "reparse": { var d = Hex(A(4)); Control(P(A(1)), 0x900A4, [.. BitConverter.GetBytes(Convert.ToUInt32(A(2), 16)), .. BitConverter.GetBytes(d.Length), .. Hex(A(3)), .. d], 0, "reparse", 0x100); return null; }
            case "casesens": { using var h = Open(P(A(1)), 0x100 | 0x80); int v = a.Length > 2 && a[2] == "off" ? 0 : 1; if (!Native.SetFileInformationByHandle(h, 23, &v, 4)) throw new IOException("casesens: " + Native.Error(Marshal.GetLastPInvokeError())); return null; }
            case "label": new DriveInfo(letter).VolumeLabel = P(A(1))[_root.Length..]; return null;
            case "flush": Flush(P(A(1))); return null;
            case "sync": FileNative.FlushVolume(letter[0]); return null;
            case "wait": Thread.Sleep((int)N(A(1)) * 1000); return null;
            case "churn":                   // FOLDER SECONDS [ROUNDS]: many logged steps that leave nothing but the last attribute list
                {
                    var t = Stopwatch.StartNew(); var i = 0; var v = new[] { Hex("AA*16000"), Hex("BB*16000") }; var f = P(A(1));
                    for (; t.Elapsed.TotalSeconds < N(A(2)) && (a.Length <= 3 || i < N(A(3))); i++) { Write($@"{f}\old{i % 1000}", 0, "old"u8.ToArray()); for (var k = 1; k <= 4; k++) FileNative.SetEa(f, "x" + k, 0, v[i % 2]); File.Delete($@"{f}\old{i % 1000}"); if (i % 20 == 0) Flush(f); }
                    return $"{i} rounds";
                }
            case "refsutil": return Run("refsutil.exe", string.Join(' ', a.Skip(1)).Replace("{T}", letter));
            case "format": return Run("cmd.exe", $"/c echo Y| format.com {letter} {string.Join(' ', a.Skip(1))} /Y /Q 2>&1");       // OPTIONS: the volume made anew over the old one
            case "close": return Run(Environment.ProcessPath!, $@"close \\.\{letter}") + (Directory.GetFileSystemEntries(_root).Length is var n2 ? $" / open again, {n2} names" : "");
            default: throw new IOException("no such step");
        }
    }
}
