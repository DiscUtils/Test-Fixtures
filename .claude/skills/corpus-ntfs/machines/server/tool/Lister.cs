using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using LabFixtures.Native;
using Microsoft.Win32.SafeHandles;

namespace Corpus.Ntfs;

/// <summary>
/// What Windows shows of one mounted NTFS volume, as a view of the corpus (_shared/fixture.md section 4): the first line is the volume,
/// then one line per name, sorted by the UTF-8 bytes of the path. The order of the walk is part of the answer:
///   1. every folder is listed, parents first, before any file is opened (opening one may bring its index entry up to date);
///   2. every object is opened as itself (never through a reparse point) and its record is asked;
///   3. with again: every folder is listed a second time, and an entry that changed is shown as ntfs:index_after.
/// The index entry's copies of sizes, times and flags are under ntfs:index, the record's own values under the common keys.
/// A call that Windows refuses is in errors, and the values it would have given are null.
/// </summary>
internal sealed unsafe class Lister(string root)
{
    private const uint WofTag = 0x80000017, DedupTag = 0x80000013;
    private const uint ReadMeta = 0x20088, SystemSecurity = 0x01000000, ReadData = 1;   // READ_CONTROL, attributes and EAs

    private sealed class Entry
    {
        public string Path = "";
        public string Name = "";
        public string? Short;
        public Entry? Parent;
        public long Id, Size, Allocated;
        public long[] Times = new long[4];      // created, accessed, written, changed
        public uint Attributes, EaOrTag;
        public bool IsFolder => (Attributes & 0x10) != 0;
        public bool Same(Entry o) => Size == o.Size && Allocated == o.Allocated && Attributes == o.Attributes && EaOrTag == o.EaOrTag && Times.AsSpan().SequenceEqual(o.Times);
    }

    private readonly List<Entry> _entries = [];
    private readonly Dictionary<string, string> _folderErrors = [];
    private readonly List<Entry> _encoded = [];
    private string? _attachError, _detachError;
    private uint _serial;
    private Dictionary<long, string>? _folders;
    private SafeFileHandle _root = null!;

    public int Write(string fixture, string output, bool again)
    {
        foreach (var p in new[] { "SeBackupPrivilege", "SeRestorePrivilege", "SeSecurityPrivilege", "SeManageVolumePrivilege" }) FileNative.EnablePrivilege(p);
        _root = Open(root, ReadMeta) ?? throw new IOException($"the root cannot be opened: {Native.Error(Marshal.GetLastPInvokeError())}");
        _detachError = Native.Filter("wof", _root, false);
        if (Win32.GetFileInformationByHandle(_root, out var ri)) _serial = ri.VolumeSerial;
        var queue = new Queue<Entry>(); var top = new Entry { Attributes = 0x10, Id = (long)ri.IndexHigh << 32 | ri.IndexLow };
        queue.Enqueue(top);
        while (queue.TryDequeue(out var folder))
        {
            foreach (var e in ReadFolder(folder, _folderErrors))
            {
                _entries.Add(e); e.Parent = folder;
                if (!e.IsFolder) continue;
                for (var p = folder; p is not null && !_folderErrors.ContainsKey(e.Path); p = p.Parent)
                    if (p.Id == e.Id) _folderErrors[e.Path] = "LOOP: the entry leads back to a folder above it; not listed";
                if (!_folderErrors.ContainsKey(e.Path)) queue.Enqueue(e);
            }
        }

        var lines = _entries.Prepend(new Entry { Attributes = 0x10 }).Select(e => (Key: Encoding.UTF8.GetBytes("/" + e.Path), Entry: e)).ToList();
        lines.Sort((a, b) => a.Key.AsSpan().SequenceCompareTo(b.Key));
        var done = lines.Select(l => Line(w => WriteEntry(w, l.Entry))).ToList();
        if (again)
        {
            var second = new Dictionary<string, Entry>(); var errors2 = new Dictionary<string, string>();
            foreach (var f in _entries.Where(e => e.IsFolder).Prepend(new Entry { Attributes = 0x10 }).ToList())
                if (!_folderErrors.ContainsKey(f.Path)) foreach (var e in ReadFolder(f, errors2)) second[e.Path] = e;
            foreach (var (k, v) in errors2) throw new IOException($"the second listing of /{k}: {v}");
            var added = second.Keys.Except(_entries.Select(e => e.Path)).ToList();
            if (_folderErrors.Count == 0 && added.Count > 0) throw new IOException($"/{added[0]} is new in the second listing");
            for (var i = 0; i < done.Count; i++)
                if (!second.TryGetValue(lines[i].Entry.Path, out var n)) { if (lines[i].Entry.Path == "" || errors2.Count != 0 || _folderErrors.Count != 0) continue;
                    // An entry whose file the driver refused may be gone by the second listing; its line keeps the errors.
                    if (done[i].Contains("\"errors\":{")) Console.WriteLine($"gone from the second listing: /{lines[i].Entry.Path}"); else throw new IOException($"/{lines[i].Entry.Path} is gone from the second listing"); }
                else if (!n.Same(lines[i].Entry))
                    done[i] = done[i][..^1] + ",\"ntfs:index_after\":" + Line(w => WriteIndex(w, n)) + "}";
        }

        if (_encoded.Count > 0)
        {
            _attachError = Native.Filter("wof", _root, true);
            for (var i = 0; i < done.Count; i++)
                if (_encoded.Contains(lines[i].Entry)) done[i] = done[i][..^1] + "," + Line(w => Decoded(w, lines[i].Entry))[1..];
        }

        using var f2 = new StreamWriter(output, false, new UTF8Encoding(false)) { NewLine = "\n" };
        f2.WriteLine(Line(w => WriteVolume(w, fixture)));
        foreach (var d in done) f2.WriteLine(d);
        Console.WriteLine($"listed {_entries.Count} names");
        return 0;
    }

    private static string Line(Action<Utf8JsonWriter> write)
    {
        using var m = new MemoryStream();
        using (var w = new Utf8JsonWriter(m, new JsonWriterOptions { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping })) { w.WriteStartObject(); write(w); w.WriteEndObject(); }
        return Encoding.UTF8.GetString(m.ToArray());
    }

    private static SafeFileHandle? Open(string path, uint access, uint flags = Win32.FlagBackupSemantics | Win32.FlagOpenReparsePoint)
    {
        var h = Win32.CreateFile(path, access | 0x100000, Win32.ShareAll, 0, Win32.OpenExisting, flags, 0);
        if (!h.IsInvalid) return h;
        var e = Marshal.GetLastPInvokeError(); h.Dispose(); Marshal.SetLastPInvokeError(e);
        return null;
    }

    private string Full(Entry e) => root + e.Path.Replace('/', '\\');

    /// <summary>The object of an entry: by its path, and by its number where the path leads to another one (names that differ only in case).</summary>
    private SafeFileHandle? Open(Entry e, uint access, bool through = false)
    {
        var flags = Win32.FlagBackupSemantics | (through ? 0 : Win32.FlagOpenReparsePoint);
        if (e.Path == "") return Open(root, access, flags);
        var h = Open(Full(e), access, flags);
        var error = Marshal.GetLastPInvokeError();
        if (h is not null && Win32.GetFileInformationByHandle(h, out var i) && ((long)i.IndexHigh << 32 | i.IndexLow) == e.Id && i.VolumeSerial == _serial) return h;
        // the path may be too long, lead through a reparse folder or to another name; an answer about the path is not one about the object
        h?.Dispose();
        var byId = Native.OpenById(_root, e.Id, access | 0x100000, flags);
        if (byId is null && h is null) Marshal.SetLastPInvokeError(error);
        return byId;
    }

    private List<Entry> ReadFolder(Entry folder, Dictionary<string, string> errors)
    {
        var result = new List<Entry>();
        using var h = Open(folder, ReadData | 0x80);
        if (h is null) { errors[folder.Path] = Native.Error(Marshal.GetLastPInvokeError()); return result; }
        var buffer = new long[8192];
        var cls = 11;
        for (; Win32.GetFileInformationByHandleEx(h, cls, buffer, 65536); cls = 10)       // 11: from the start; 10: go on
        {
            fixed (long* p = buffer)
            {
                for (var b = (byte*)p; ; b += *(uint*)b)
                {
                    var e = new Entry { Size = *(long*)(b + 40), Allocated = *(long*)(b + 48), Attributes = *(uint*)(b + 56), EaOrTag = *(uint*)(b + 64), Id = *(long*)(b + 96) };
                    for (var k = 0; k < 4; k++) e.Times[k] = *(long*)(b + 8 + 8 * k);
                    if (b[68] != 0) e.Short = new string((char*)(b + 70), 0, b[68] / 2);
                    e.Name = new string((char*)(b + 104), 0, (int)(*(uint*)(b + 60) / 2));
                    e.Path = folder.Path == "" ? e.Name : folder.Path + "/" + e.Name;
                    if (e.Name is not ("." or "..")) result.Add(e);
                    if (*(uint*)b == 0) break;
                }
            }
        }

        var last = Marshal.GetLastPInvokeError();
        // 18: no more files. 2 at the first call: a folder with no entry at all, not even "." (the root of an empty FAT or exFAT volume)
        if (last != 18 && !(last == 2 && cls == 11)) errors[folder.Path] = Native.Error(last);
        return result;
    }

    // ---- the lines ----

    private void WriteVolume(Utf8JsonWriter w, string fixture)
    {
        w.WriteString("fixture", fixture);
        w.WriteStartObject("volume");
        w.WriteString("format", "ntfs");
        var errors = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (_detachError is not null) errors["detach_wof"] = _detachError + ": files of WOF are shown decoded, as if they were ordinary";
        var label = stackalloc char[64]; var fs = stackalloc char[64];
        if (Native.GetVolumeInformationByHandle(_root, label, 64, out _, out var longest, out var flags, fs, 64))
        {
            w.WriteString("label", new string(label)); w.WriteString("ntfs:file_system_name", new string(fs));
            w.WriteNumber("ntfs:longest_name", longest); Names(w, "ntfs:volume_features", flags, Words.Features);
        }
        else errors["volume_information"] = Native.Error(Marshal.GetLastPInvokeError());

        using var v = Open(root.TrimEnd('\\'), 0x80000000, 0);
        if (v is null) errors["open_volume"] = Native.Error(Marshal.GetLastPInvokeError());
        else
        {
            var d = Ask(v, 0x90064, null, 256, "FSCTL_GET_NTFS_VOLUME_DATA", errors);
            if (d is { Length: >= 104 })
            {
                long L(int o) => BitConverter.ToInt64(d, o); uint I(int o) => BitConverter.ToUInt32(d, o); ushort S(int o) => BitConverter.ToUInt16(d, o);
                w.WriteString("uuid", L(0).ToString("x16"));
                w.WriteNumber("bytes", L(8) * I(40)); w.WriteNumber("sector_size", I(40));
                // of a volume listed on a writable child the numbers are the child's: rules.md section 3
                w.WriteStartObject("space"); w.WriteNumber("size", L(16) * I(44)); w.WriteNumber("free", L(24) * I(44)); w.WriteString("by", "windows"); w.WriteEndObject();
                w.WriteString("ntfs:version", $"{S(100)}.{S(102)}");
                w.WriteNumber("ntfs:clusters", L(16)); w.WriteNumber("ntfs:free_clusters", L(24)); w.WriteNumber("ntfs:reserved_clusters", L(32));
                w.WriteNumber("ntfs:cluster_size", I(44)); w.WriteNumber("ntfs:record_size", I(48));
                w.WriteNumber("ntfs:mft_valid_length", L(56)); w.WriteNumber("ntfs:mft_cluster", L(64)); w.WriteNumber("ntfs:mft_mirror_cluster", L(72));
                // after the documented members the current headers have the physical sector size and the version of the log
                if (d.Length >= 112) { w.WriteNumber("ntfs:physical_sector_size", I(104)); w.WriteString("ntfs:log_version", $"{S(108)}.{S(110)}"); }
            }

            d = Ask(v, 0x90078, null, 4, "FSCTL_IS_VOLUME_DIRTY", errors);
            if (d is { Length: 4 }) w.WriteBoolean("ntfs:dirty", (d[0] & 1) != 0);
        }

        Errors(w, errors);
        w.WriteEndObject();
    }

    private static void WriteIndex(Utf8JsonWriter w, Entry e)
    {
        w.WriteNumber("size", e.Size); w.WriteNumber("allocated", e.Allocated);
        Times(w, e.Times); Names(w, "attributes", e.Attributes, Words.Attributes);
        if ((e.Attributes & 0x400) != 0) w.WriteString("reparse_tag", Words.Tag(e.EaOrTag)); else w.WriteNumber("ea_size", e.EaOrTag);
    }

    private static void Times(Utf8JsonWriter w, long[]? t)
    {
        foreach (var (k, i) in new[] { ("mtime", 2), ("atime", 1), ("ctime", 3), ("btime", 0) })
            if (t is null) w.WriteNull(k); else w.WriteString(k, Words.Time(t[i]));
    }

    private static void Names(Utf8JsonWriter w, string key, uint value, (uint Bit, string Name)[] table)
    {
        w.WriteStartArray(key);
        foreach (var (bit, name) in table) if ((value & bit) != 0) { w.WriteStringValue(name); value &= ~bit; }
        for (var k = 0; k < 32; k++) if ((value >> k & 1) != 0) w.WriteStringValue($"unknown_0x{1u << k:x}");
        w.WriteEndArray();
    }

    private static void Errors(Utf8JsonWriter w, SortedDictionary<string, string> errors)
    {
        if (errors.Count == 0) { w.WriteNull("errors"); return; }
        w.WriteStartObject("errors");
        foreach (var (k, v) in errors) w.WriteString(k, v);
        w.WriteEndObject();
    }

    private static byte[]? Ask(SafeFileHandle h, uint code, byte[]? input, int size, string what, SortedDictionary<string, string> errors, params int[] none)
    {
        var o = new byte[size];
        if (Win32.DeviceIoControl(h, code, input, (uint)(input?.Length ?? 0), o, (uint)size, out var n, 0)) return o[..(int)n];
        var e = Marshal.GetLastPInvokeError();
        if (!none.Contains(e)) errors[what] = Native.Error(e);
        return null;
    }

    private void WriteEntry(Utf8JsonWriter w, Entry e)
    {
        var errors = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (_folderErrors.TryGetValue(e.Path, out var fe)) errors["readdir"] = fe;
        w.WriteString("path", "/" + e.Path);
        w.WriteString("ntfs:path_raw", Words.Broken(e.Path) ? Convert.ToHexStringLower(MemoryMarshal.AsBytes(("/" + e.Path).AsSpan())) : null);
        if (Words.Broken(e.Name)) w.WriteString("name_raw", Convert.ToHexStringLower(MemoryMarshal.AsBytes(e.Name.AsSpan())));
        // the right to read the audit list is asked for first; without it the rest is still read
        using var h = Open(e, ReadMeta | SystemSecurity) ?? Open(e, ReadMeta) ?? Open(e, 0x80);
        if (h is null) errors["open"] = Native.Error(Marshal.GetLastPInvokeError());

        long[]? times = null; uint attributes = e.Attributes; long size = 0, allocated = 0; Win32.ByHandleFileInformation info = default; bool known = false, counted = false;
        if (h is not null)
        {
            var b = new long[5];
            if (Win32.GetFileInformationByHandleEx(h, 0, b, 40)) { times = b[..4]; attributes = (uint)b[4]; } else errors["FileBasicInfo"] = Native.Error(Marshal.GetLastPInvokeError());
            var s = new long[3];
            if (Win32.GetFileInformationByHandleEx(h, 1, s, 24)) { allocated = s[0]; size = s[1]; known = true; } else errors["FileStandardInfo"] = Native.Error(Marshal.GetLastPInvokeError());
            counted = Win32.GetFileInformationByHandle(h, out info); if (!counted) errors["GetFileInformationByHandle"] = Native.Error(Marshal.GetLastPInvokeError());
        }

        var folder = (attributes & 0x10) != 0;
        var reparse = h is not null && (attributes & 0x400) != 0 ? Ask(h, 0x900A8, null, 16384, "FSCTL_GET_REPARSE_POINT", errors) : null;
        var tag = reparse is { Length: >= 8 } ? BitConverter.ToUInt32(reparse, 0) : 0;
        var target = Target(reparse, tag);
        if (target is null && (tag is 0xA000000C or 0xA0000003)) errors["target"] = "the names lie outside the reparse data";
        w.WriteString("type", tag == 0xA000000C ? "symlink" : folder ? "dir" : "file");
        if (known && !folder) w.WriteNumber("size", size); else w.WriteNull("size");
        Security(w, h, errors);
        if (!counted) { w.WriteNull("nlink"); w.WriteNull("object"); }
        else { w.WriteNumber("nlink", info.Links); w.WriteNumber("object", (ulong)info.IndexHigh << 32 | info.IndexLow); }
        Times(w, times);
        Eas(w, h, errors);
        if (target is null) w.WriteNull("target"); else w.WriteString("target", target.Value.Substitute);

        // the streams: the unnamed one is the content
        var streams = h is null ? [] : Streams(h, errors);
        w.WritePropertyName("content");
        if (folder || !known || !streams.Any(s => s.Name == "::$DATA")) w.WriteNullValue();
        else using (var d = Open(e, ReadData | 0x80)) Content(w, d, size, "read", errors);
        w.WriteString("category", e.Path == "" || e.Path == "System Volume Information" || e.Path.StartsWith("System Volume Information/", StringComparison.Ordinal) ? "driver-created" : "ordinary");

        if (e.Path == "") w.WriteNull("ntfs:index"); else { w.WriteStartObject("ntfs:index"); WriteIndex(w, e); w.WriteEndObject(); }
        w.WriteString("ntfs:short_name", e.Short);
        Names(w, "ntfs:attributes", attributes, Words.Attributes);
        if (known) w.WriteNumber("ntfs:allocated", allocated); else w.WriteNull("ntfs:allocated");
        w.WriteStartObject("ntfs:streams");
        foreach (var s in streams.Where(s => s.Name != "::$DATA").OrderBy(s => s.Name, StringComparer.Ordinal))
        {
            w.WriteStartObject(s.Name[1..^6]);
            w.WriteNumber("size", s.Size); w.WriteNumber("allocated", s.Allocated);
            using var d = Native.OpenStream(h!, s.Name, ReadData | 0x100080);
            Extents(w, "runs", d, "runs:" + s.Name, errors);
            w.WritePropertyName("content"); Content(w, d, s.Size, "read:" + s.Name, errors);
            w.WriteEndObject();
        }

        w.WriteEndObject();
        if (h is null)
        {
            foreach (var k in new[] { "ntfs:runs", "ntfs:valid_length", "ntfs:links", "ntfs:reparse", "ntfs:object_id", "ntfs:compression", "ntfs:usn", "ntfs:case_sensitive", "ntfs:content_through_reparse" }) w.WriteNull(k);
            Errors(w, errors); return;
        }

        Extents(w, "ntfs:runs", h, "FSCTL_GET_RETRIEVAL_POINTERS", errors);
        Valid(w, h, folder, errors);
        Links(w, h, e, errors);
        if (reparse is null) w.WriteNull("ntfs:reparse");
        else
        {
            w.WriteStartObject("ntfs:reparse"); w.WriteString("tag", Words.Tag(tag)); w.WriteString("data", Convert.ToHexStringLower(reparse.AsSpan(8)));
            if (target is not null) w.WriteString("print_name", target.Value.Print);
            w.WriteEndObject();
        }

        var id = Ask(h, 0x9009C, null, 64, "FSCTL_GET_OBJECT_ID", errors, 2);
        w.WriteString("ntfs:object_id", id is null ? null : Convert.ToHexStringLower(id));
        var c = Ask(h, 0x9003C, null, 2, "FSCTL_GET_COMPRESSION", errors);
        w.WriteString("ntfs:compression", c is null ? null : BitConverter.ToUInt16(c) switch { 0 => "none", 2 => "lznt1", var x => $"unknown_{x}" });
        var usn = Ask(h, 0x900EB, null, 1024, "FSCTL_READ_FILE_USN_DATA", errors);
        // its SecurityId member is always 0 here, whatever the record holds: left out
        if (usn is { Length: >= 60 } && BitConverter.ToUInt16(usn, 4) == 2) w.WriteNumber("ntfs:usn", BitConverter.ToInt64(usn, 24)); else { w.WriteNull("ntfs:usn"); if (usn is not null) errors["FSCTL_READ_FILE_USN_DATA"] = "a record of another version"; }
        var cs = new long[1];
        if (folder && Win32.GetFileInformationByHandleEx(h, 23, cs, 4)) w.WriteBoolean("ntfs:case_sensitive", (cs[0] & 1) != 0);
        else { if (folder) errors["FileCaseSensitiveInfo"] = Native.Error(Marshal.GetLastPInvokeError()); w.WriteNull("ntfs:case_sensitive"); }
        // of a file that a filter decodes, the content as the filter gives it follows in Decoded()
        if (tag is WofTag or DedupTag) _encoded.Add(e); else w.WriteNull("ntfs:content_through_reparse");
        Errors(w, errors);
    }

    /// <summary>
    /// The content through the reparse point. The filter of deduplication is on every volume once the role is there. That of WOF is put on
    /// a volume that has WOF files when it is mounted, and then it hides the reparse point, the stream with the compressed data and the
    /// hole of the unnamed stream from every open. So WOF is taken off first, and put on last, when everything else has been read.
    /// </summary>
    private void Decoded(Utf8JsonWriter w, Entry e)
    {
        w.WriteStartObject("ntfs:content_through_reparse");
        var errors = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (_attachError is not null) errors["attach_wof"] = _attachError;
        using (var d = Open(e, ReadData | 0x80, true))
        {
            if (d is null) errors["open"] = Native.Error(Marshal.GetLastPInvokeError());
            else if (new long[3] is var s && !Win32.GetFileInformationByHandleEx(d, 1, s, 24)) errors["FileStandardInfo"] = Native.Error(Marshal.GetLastPInvokeError());
            else { w.WriteNumber("size", s[1]); w.WritePropertyName("content"); Content(w, d, s[1], "read", errors); }
        }

        Errors(w, errors); w.WriteEndObject();
    }

    private static (string Substitute, string Print)? Target(byte[]? r, uint tag)
    {
        if (r is null || tag is not (0xA000000C or 0xA0000003)) return null;
        var at = tag == 0xA000000C ? 20 : 16;
        string? N(int o) { int a = at + BitConverter.ToUInt16(r, o), n = BitConverter.ToUInt16(r, o + 2); return a + n <= r.Length ? Encoding.Unicode.GetString(r, a, n) : null; }
        return r.Length < at || N(8) is not { } text ? null : (text, N(12) ?? "");
    }

    private static void Security(Utf8JsonWriter w, SafeFileHandle? h, SortedDictionary<string, string> errors)
    {
        byte[]? sd = null;
        if (h is not null)
            foreach (var what in new uint[] { 0x7F, 7 })    // all parts of the system list (audit, label, attributes, scope), else none
            {
                var b = new byte[0x20000];
                if (Win32.GetKernelObjectSecurity(h, what, b, (uint)b.Length, out var n)) { sd = b[..(int)n]; break; }
                errors[what == 0x7F ? "security:sacl" : "security"] = Native.Error(Marshal.GetLastPInvokeError());
            }

        if (sd is null) { w.WriteNull("owner"); w.WriteNull("ntfs:security_descriptor"); return; }
        var sddl = Native.Sddl(sd); if (sddl is null) errors["sddl"] = Native.Error(Marshal.GetLastPInvokeError());
        w.WriteStartObject("owner"); w.WriteString("sddl", sddl); w.WriteEndObject();
        w.WriteString("ntfs:security_descriptor", Convert.ToHexStringLower(sd));
    }

    private static void Eas(Utf8JsonWriter w, SafeFileHandle? h, SortedDictionary<string, string> errors)
    {
        w.WriteStartObject("xattrs");
        if (h is not null)
        {
            var b = new byte[0x20000];
            var status = Win32.NtQueryEaFile(h, out var io, b, (uint)b.Length, false, 0, 0, 0, true);
            if (status == 0)
                for (int p = 0, end = (int)io.Information; p + 8 <= end;)
                {
                    int next = BitConverter.ToInt32(b, p), n = b[p + 5], v = BitConverter.ToUInt16(b, p + 6);
                    w.WriteStartObject(Encoding.Latin1.GetString(b, p + 8, n));
                    w.WriteNumber("bytes", v); w.WriteString("sha256", Convert.ToHexStringLower(SHA256.HashData(b.AsSpan(p + 9 + n, v)))); w.WriteBoolean("ntfs:need_ea", (b[p + 4] & 0x80) != 0);
                    w.WriteEndObject();
                    if (next <= 0) break;
                    p += next;
                }
            else if (status != unchecked((int)0xC0000052)) errors["NtQueryEaFile"] = $"STATUS_{status:X8}";       // C0000052: it has none
        }

        w.WriteEndObject();
    }

    private static List<(string Name, long Size, long Allocated)> Streams(SafeFileHandle h, SortedDictionary<string, string> errors)
    {
        var result = new List<(string, long, long)>();
        for (var size = 1 << 16; ; size *= 4)
        {
            var b = new long[size / 8];
            if (!Win32.GetFileInformationByHandleEx(h, 7, b, (uint)size))
            {
                var e = Marshal.GetLastPInvokeError();
                if (e is 234 or 122 && size < 1 << 26) continue;       // more data than the buffer holds
                if (e != 38) errors["FileStreamInfo"] = Native.Error(e);        // 38: it has none
                return result;
            }

            fixed (long* q = b)
                for (var p = (byte*)q; ; p += *(uint*)p)
                {
                    result.Add((new string((char*)(p + 24), 0, (int)(*(uint*)(p + 4) / 2)), *(long*)(p + 8), *(long*)(p + 16)));
                    if (*(uint*)p == 0) return result;
                }
        }
    }

    private static void Content(Utf8JsonWriter w, SafeFileHandle? h, long size, string what, SortedDictionary<string, string> errors)
    {
        if (h is null) { errors[what] = Native.Error(Marshal.GetLastPInvokeError()); w.WriteNullValue(); return; }
        // the ranges that have clusters; the rest are the holes
        var data = new List<(long From, long To)>();
        for (long at = 0; at < size;)
        {
            var q = new byte[16]; BitConverter.GetBytes(at).CopyTo(q, 0); BitConverter.GetBytes(size - at).CopyTo(q, 8);
            var o = new byte[65536];
            var ok = Win32.DeviceIoControl(h, 0x940CF, q, 16, o, 65536, out var n, 0); var e = Marshal.GetLastPInvokeError();
            if (!ok && e != 234) { errors["FSCTL_QUERY_ALLOCATED_RANGES" + (what == "read" ? "" : ":" + what)] = Native.Error(e); data = [(0, size)]; break; }
            for (var i = 0; i + 16 <= n; i += 16) { var f = BitConverter.ToInt64(o, i); data.Add((f, Math.Min(size, f + BitConverter.ToInt64(o, i + 8)))); }
            if (ok || n == 0) break;
            if (data[^1].To <= at) { errors["FSCTL_QUERY_ALLOCATED_RANGES" + (what == "read" ? "" : ":" + what)] = "NO_PROGRESS: the answer does not move on"; data = [(0, size)]; break; }
            at = data[^1].To;
        }

        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var buffer = new byte[1 << 20];
        foreach (var (from, to) in data)
            for (var at = from; at < to;)
            {
                int n;
                if (!Native.Read(h, at, buffer.AsSpan(0, (int)Math.Min(buffer.Length, to - at)), out n)) { errors[what] = Native.Error(Marshal.GetLastPInvokeError()); w.WriteNullValue(); return; }
                if (n == 0) { errors[what] = "SHORT_READ"; w.WriteNullValue(); return; }
                hash.AppendData(buffer, 0, n); at += n;
            }

        w.WriteStartObject(); w.WriteString("sha256", Convert.ToHexStringLower(hash.GetHashAndReset()));
        w.WriteStartArray("holes");
        long end = 0;
        foreach (var (from, to) in data) { if (from > end) Hole(end, from); end = to; }
        if (end < size) Hole(end, size);
        w.WriteEndArray(); w.WriteEndObject();
        void Hole(long a, long b) { w.WriteStartArray(); w.WriteNumberValue(a); w.WriteNumberValue(b - a); w.WriteEndArray(); }
    }

    /// <summary>[first cluster of the file, cluster of the volume or -1, number of clusters]; null where nothing lies outside the record.</summary>
    private static void Extents(Utf8JsonWriter w, string key, SafeFileHandle? h, string what, SortedDictionary<string, string> errors)
    {
        if (h is null) { w.WriteNull(key); return; }
        var runs = new List<(long, long, long)>();
        for (long at = 0; ;)
        {
            var o = new byte[65536];
            var ok = Win32.DeviceIoControl(h, 0x90073, BitConverter.GetBytes(at), 8, o, 65536, out _, 0); var e = Marshal.GetLastPInvokeError();
            if (!ok && e == 38) break;
            if (!ok && e != 234) { errors[what] = Native.Error(e); w.WriteNull(key); return; }
            var count = BitConverter.ToInt32(o, 0); var vcn = BitConverter.ToInt64(o, 8);
            for (var i = 0; i < count; i++) { long next = BitConverter.ToInt64(o, 16 + 16 * i), lcn = BitConverter.ToInt64(o, 24 + 16 * i); runs.Add((vcn, lcn, next - vcn)); vcn = next; }
            if (ok || count == 0) break;
            if (vcn <= at) { errors[what] = "NO_PROGRESS: the answer does not move on"; w.WriteNull(key); return; }
            at = vcn;
        }

        if (runs.Count == 0) { w.WriteNull(key); return; }
        w.WriteStartArray(key);
        foreach (var (v, l, n) in runs) { w.WriteStartArray(); w.WriteNumberValue(v); w.WriteNumberValue(l); w.WriteNumberValue(n); w.WriteEndArray(); }
        w.WriteEndArray();
    }

    private static void Valid(Utf8JsonWriter w, SafeFileHandle h, bool folder, SortedDictionary<string, string> errors)
    {
        var o = folder ? null : Ask(h, 0x90284, null, 4096, "FSCTL_QUERY_FILE_REGIONS", errors);
        if (o is null) { w.WriteNull("ntfs:valid_length"); return; }
        long end = 0;
        for (var i = 0; i < BitConverter.ToInt32(o, 8); i++) if ((BitConverter.ToUInt32(o, 32 + 24 * i) & 1) != 0) end = Math.Max(end, BitConverter.ToInt64(o, 16 + 24 * i) + BitConverter.ToInt64(o, 24 + 24 * i));
        w.WriteNumber("ntfs:valid_length", end);
    }

    /// <summary>Every long name of the object, asked through its handle: a question by path can be refused, or reach a name that differs in case.</summary>
    private void Links(Utf8JsonWriter w, SafeFileHandle h, Entry e, SortedDictionary<string, string> errors)
    {
        if (e.Path == "") { w.WriteNull("ntfs:links"); return; }
        _folders ??= _entries.Where(x => x.IsFolder).GroupBy(x => x.Id).ToDictionary(g => g.Key, g => g.First().Path + "/");
        var b = new byte[1 << 20]; var status = Native.QueryFile(h, b, 46);         // FileHardLinkInformation
        if (status != 0) { errors["FileHardLinkInformation"] = $"STATUS_{status:X8}"; w.WriteNull("ntfs:links"); return; }
        var all = new List<string>();
        for (var p = 8; ; p += BitConverter.ToInt32(b, p))
        {
            var parent = BitConverter.ToInt64(b, p + 8);
            var folder = (parent & 0xFFFFFFFFFFFF) == 5 ? "" : _folders.TryGetValue(parent, out var f) ? f : $"?{parent:x}/";
            all.Add("/" + folder + Encoding.Unicode.GetString(b, p + 20, BitConverter.ToInt32(b, p + 16) * 2));
            if (BitConverter.ToInt32(b, p) == 0) break;
        }

        all.Sort(StringComparer.Ordinal);
        w.WriteStartArray("ntfs:links"); foreach (var a in all) w.WriteStringValue(a); w.WriteEndArray();
    }
}
