using System.Globalization;
using System.Runtime.Versioning;
using System.Security.AccessControl;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using LabFixtures.Builder;
using LabFixtures.Cli;
using LabFixtures.Content;
using LabFixtures.Images;
using LabFixtures.Native;
using LabFixtures.Processes;
using LabFixtures.Storage;

namespace LabFixtures.Ntfs;

/// <summary>
/// Builds one NTFS test image, with a manifest Windows writes by reading the volume back. All content comes from seeds, so every build
/// writes the same names, sizes and bytes; what differs between builds (file ids, times, serials, the cluster layout) is read back
/// into the manifest, and the tests compare against the manifest, never against pinned values. See <see cref="Program.Usage"/>.
/// </summary>
[SupportedOSPlatform("windows")]
internal sealed partial class NtfsBuilder : LabBuilder
{
    public static readonly string[] Scenarios = ["kitchen", "dedup", "dirtydata", "dirtynames", "dirtymeta", "readback"];

    public static readonly string[] KitchenParts =
        ["plain", "largedir", "frag", "sparse", "compressed", "wof", "ads", "hardlinks", "links", "efs", "objid", "shortnames", "casesens", "ea", "security"];

    private readonly string _scenario;
    private readonly int _sizeMB;
    private readonly bool _largeFrs;
    private readonly string _source;
    private readonly string _folder;
    private readonly IReadOnlyList<string> _parts;
    private int _clusterSize;
    private int _traced;
    private bool _securityNoted;

    public NtfsBuilder(ArgReader args)
        : base(args.Required("Name"), args.String("WorkDir", Program.DefaultWorkDir)!)
    {
        _scenario = args.Choice("Scenario", "", Scenarios);
        _sizeMB = args.Int("SizeMB", 1024, min: 1);
        _clusterSize = args.Int("ClusterSize", 4096, [512, 1024, 2048, 4096, 8192, 16384, 32768, 65536]);
        _largeFrs = args.Flag("LargeFrs");
        _source = args.String("Source", "")!;
        _folder = args.String("Folder", "")!;
        var parts = args.List("Parts");
        args.ThrowOnUnknown();
        foreach (var part in parts)
        {
            if (!KitchenParts.Contains(part))
            {
                throw new UsageException($"Unknown kitchen part {part} (known: {string.Join(", ", KitchenParts)}).");
            }
        }

        _parts = parts.Count > 0 ? parts : KitchenParts;
    }

    private bool Dirty => _scenario.StartsWith("dirty", StringComparison.Ordinal);

    private bool Readback => _scenario == "readback";

    private static readonly byte[] LogForced = Encoding.ASCII.GetBytes("log forced");

    // ---- writers ----

    private static byte[] Text(int count)
    {
        var sb = new StringBuilder();
        for (var n = 0; sb.Length < count; n++)
        {
            sb.AppendFormat(CultureInfo.CurrentCulture, "The quick brown fox jumps over the lazy dog. NTFS compression test line {0:D8}{1}", n, "\r\n");
        }

        return Encoding.ASCII.GetBytes(sb.ToString(0, count));
    }

    private static void WriteFile(string path, byte[] bytes) => NtfsNative.WriteAll(path, bytes);

    private static void WriteStream(string path, string stream, byte[] bytes) => NtfsNative.WriteAll($"{path}:{stream}", bytes);

    /// <summary>
    /// The last step of a cut-off scenario: a write forced to disk through one file. FlushFileBuffers on NTFS writes the log up to that
    /// point, so every change before it is in the copy's log. The volume itself is not flushed, so the metadata pages stay behind.
    /// </summary>
    private static void ForceLog(string path) => Files.FlushWrite(path, fs => Files.Append(fs, LogForced));

    private void OptionalTool(string what, string exe, params string[] arguments) => Optional(what, () => Tool(exe, arguments));

    private void OptionalCmd(string what, string command) => Optional(what, () => CheckCmd(command));

    private static void CheckCmd(string command)
    {
        var result = ToolRunner.Cmd(command);
        if (result.ExitCode != 0)
        {
            throw new IOException($"cmd.exe /c {command} failed ({result.ExitCode}): {result.Output.Trim()}");
        }
    }

    private static byte[] ObjectIdBytes(int seed) => Seeded.Bytes(64, seed);

    // ---- read-back ----

    private JsonObject Entry(FileSystemInfo item, string root)
    {
        var relative = item.FullName[root.Length..];
        var directory = item is DirectoryInfo;
        var full = item.FullName;
        var entry = new JsonObject { ["path"] = relative, ["directory"] = directory, ["attributes"] = (int)item.Attributes };
        if (_traced < 12)
        {
            _traced++;
            Step($"reading back {relative}");
        }

        // Read before the content is read back (that can change the access time, which is therefore not recorded).
        var basic = FileNative.BasicInfo(full);
        entry["created"] = basic[0];
        entry["modified"] = basic[2];
        entry["changed"] = basic[3];
        // "attributes" is the listing's copy (the directory entry); these are the file's own ($STANDARD_INFORMATION).
        entry["basicAttributes"] = (int)basic[4];
        var ids = NtfsNative.IdInfo(full);
        entry["fileId"] = $"0x{ids.FileId:X16}";
        entry["linkCount"] = ids.Links;
        var isReparse = (item.Attributes & FileAttributes.ReparsePoint) != 0;

        var shortName = NtfsNative.ShortName(full);
        if (!string.IsNullOrEmpty(shortName) && !shortName.Equals(item.Name, StringComparison.Ordinal))
        {
            entry["shortName"] = shortName;
        }

        // Recorded as null when the file has none (the tests check that the reader finds none).
        var objectId = NtfsNative.GetObjectId(full);
        entry["objectId"] = objectId is null ? null : new JsonObject
        {
            ["id"] = Convert.ToHexString(objectId, 0, 16),
            ["birthVolumeId"] = Convert.ToHexString(objectId, 16, 16),
            ["birthObjectId"] = Convert.ToHexString(objectId, 32, 16),
            ["domainId"] = Convert.ToHexString(objectId, 48, 16),
        };
        try
        {
            var sd = NtfsNative.Security(full);
            var raw = new RawSecurityDescriptor(sd, 0);
            entry["security"] = new JsonObject
            {
                ["sddl"] = raw.GetSddlForm(AccessControlSections.Owner | AccessControlSections.Group | AccessControlSections.Access),
                ["length"] = sd.Length,
            };
        }
        catch (Exception e) when (e is IOException or ArgumentException or UnauthorizedAccessException)
        {
            if (!_securityNoted)
            {
                _securityNoted = true;
                Notes.Add($"Security descriptors not read: {e.Message.Trim()}");
            }
        }

        var eas = FileNative.QueryEa(full);
        if (eas.Count > 0)
        {
            entry["ea"] = JsonList(eas.Select(ea => (JsonNode?)new JsonObject
            {
                ["name"] = ea.Name,
                ["flags"] = (int)ea.Flags,
                ["length"] = ea.Value.Length,
                ["sha256"] = Seeded.Sha(ea.Value),
            }));
        }

        uint tag = 0;
        if (isReparse)
        {
            var point = FileNative.QueryReparse(full);
            tag = point.Tag;
            var reparse = new JsonObject { ["tag"] = point.TagText, ["dataLength"] = point.DataLength };
            if (point.IsLink)
            {
                reparse["substituteName"] = point.SubstituteName;
                reparse["printName"] = point.PrintName;
                reparse["flags"] = point.Flags;
            }
            else
            {
                reparse["data"] = FileNative.ReparseBytes(full);
            }

            entry["reparse"] = reparse;
        }

        // A name surrogate (symbolic link, junction) is not read: Windows would follow it. Other reparse points (deduplication, WOF) are
        // read through their filter, which gives the file's content.
        var surrogate = isReparse && (tag & 0x20000000) != 0;

        var streams = new JsonArray();
        if (!surrogate)
        {
            foreach (var stream in NtfsNative.Streams(full))
            {
                var (length, sha) = NtfsNative.Hash($"{full}:{stream}", directory);
                streams.Add(new JsonObject { ["name"] = stream, ["length"] = length, ["sha256"] = sha });
            }
        }

        entry["streams"] = streams;

        if (directory)
        {
            var caseSensitive = NtfsNative.CaseSensitive(full);
            entry["caseSensitive"] = caseSensitive switch { 1 => true, 0 => false, _ => null };
            return entry;
        }

        long contentLength = 0;
        if (!surrogate)
        {
            (contentLength, var sha) = NtfsNative.Hash(full, false);
            entry["length"] = contentLength;
            entry["sha256"] = sha;
        }

        entry["compressedSize"] = NtfsNative.CompressedSize(full);
        if ((item.Attributes & FileAttributes.SparseFile) != 0 && !surrogate)
        {
            entry["allocatedRanges"] = JsonList(NtfsNative.AllocatedRanges(full, contentLength).Select(r => (JsonNode?)new JsonArray(r.Offset, r.Length)));
        }

        var links = NtfsNative.HardLinks(full);
        if (links.Count > 1)
        {
            entry["hardLinks"] = Strings(links);
        }

        entry["listedLength"] = ManifestWalk.ListedLength((FileInfo)item);
        return entry;
    }

    private JsonArray Manifest(string root) => ManifestWalk.Walk(root, skipSystemVolumeInformationEverywhere: false, Entry);

    // ---- the content of each part; root ends with a backslash ----

    private void WritePlain(string root)
    {
        Files.Directories($"{root}docs", $@"{root}docs\sub", $"{root}empty");
        WriteFile($"{root}small.txt", Seeded.Utf8("small resident file"));
        WriteFile($@"{root}docs\medium.bin", Seeded.Bytes(200000, 11));
        WriteFile($@"{root}docs\sub\large.bin", Seeded.Bytes(3000000, 12));
        WriteFile($@"{root}docs\MiXeD Case.TXT", Seeded.Bytes(5000, 13));
        WriteFile($@"{root}docs\zero.bin", []);
        WriteFile($@"{root}docs\edge-700.bin", Seeded.Bytes(700, 14));      // resident in a 1 KiB record
        WriteFile($@"{root}docs\edge-1000.bin", Seeded.Bytes(1000, 15));    // non-resident in a 1 KiB record, resident in a 4 KiB one
        WriteFile($@"{root}docs\cluster-4097.bin", Seeded.Bytes(4097, 16));
        WriteFile($"{root}ünïcødé-文件.txt", Seeded.Utf8("unicode name"));
        var deep = $"{root}deep";
        for (var level = 1; level <= 20; level++)
        {
            deep += $@"\level{level}";
        }

        Directory.CreateDirectory(deep);
        WriteFile($@"{deep}\bottom.txt", Seeded.Ascii("twenty levels down"));
        foreach (var (file, attributes) in new[] { ("readonly.txt", FileAttributes.ReadOnly), ("hidden.txt", FileAttributes.Hidden), ("system.txt", FileAttributes.System), ("archive-off.txt", FileAttributes.Normal) })
        {
            WriteFile($"{root}{file}", Seeded.Ascii(file));
            File.SetAttributes($"{root}{file}", attributes);
        }

        WriteFile($"{root}old.txt", Seeded.Ascii("back-dated"));
        File.SetCreationTimeUtc($"{root}old.txt", new DateTime(1999, 12, 31, 23, 59, 58, DateTimeKind.Utc));
        File.SetLastWriteTimeUtc($"{root}old.txt", new DateTime(2001, 2, 3, 4, 5, 6, DateTimeKind.Utc));
        // Valid data length below the size: the end moved up without writing.
        WriteFile($"{root}grown.bin", Seeded.Bytes(30000, 17));
        Files.FlushWrite($"{root}grown.bin", fs => fs.SetLength(2000000));
    }

    private static string LargeDirName(int i) => string.Format(CultureInfo.InvariantCulture, "f{0:D4}-{1}.txt", i, new string('x', i % 40));

    private static void WriteLargeDir(string root)
    {
        Directory.CreateDirectory($"{root}many");
        for (var i = 0; i <= 2999; i++)
        {
            WriteFile($@"{root}many\{LargeDirName(i)}", Seeded.Ascii($"file {i}"));
        }

        for (var i = 0; i <= 2999; i += 3)
        {
            Files.Delete($@"{root}many\{LargeDirName(i)}");
        }
    }

    private void WriteFrag(string root)
    {
        Directory.CreateDirectory($"{root}links");
        // A sparse file with every other sparse unit (16 clusters, the smallest range NTFS deallocates) zeroed: 600 data runs and as many
        // holes at 4 KiB clusters (40 at 64 KiB, to keep the file small), more than one 1 KiB file record holds.
        var unit = 16 * _clusterSize;
        var pairs = Math.Max(40, (int)Math.Round(600.0 * 4096 / _clusterSize, MidpointRounding.ToEven));
        using (var fs = new FileStream($"{root}holes.bin", FileMode.CreateNew, FileAccess.Write, FileShare.None))
        {
            for (var i = 0; i < 2 * pairs; i++)
            {
                fs.Write(Seeded.Bytes(unit, 2100 + i));
            }
        }

        NtfsNative.SetSparse($"{root}holes.bin");
        for (var i = 1; i < 2 * pairs; i += 2)
        {
            NtfsNative.ZeroData($"{root}holes.bin", (long)i * unit, unit);
        }

        // Two files grown in turn, each append forced to disk, so their clusters interleave.
        using (var a = new FileStream($"{root}grow-a.bin", FileMode.CreateNew, FileAccess.Write, FileShare.None))
        using (var b = new FileStream($"{root}grow-b.bin", FileMode.CreateNew, FileAccess.Write, FileShare.None))
        {
            var rng = new Random(22);
            var chunk = new byte[_clusterSize];
            for (var i = 1; i <= 600; i++)
            {
                rng.NextBytes(chunk);
                a.Write(chunk);
                a.Flush(true);
                rng.NextBytes(chunk);
                b.Write(chunk);
                b.Flush(true);
            }
        }

        // 200 names: the $FILE_NAME attributes no longer fit in one record.
        WriteFile($@"{root}links\target.bin", Seeded.Bytes(12345, 23));
        for (var i = 1; i <= 200; i++)
        {
            FileNative.HardLink($@"{root}links\name-with-some-length-{i:D3}.bin", $@"{root}links\target.bin");
        }

        // 60 named streams on one file.
        WriteFile($"{root}streams.bin", Seeded.Bytes(1000, 24));
        for (var i = 1; i <= 60; i++)
        {
            WriteStream($"{root}streams.bin", $"stream{i:D2}", Seeded.Bytes(100 * i, 2400 + i));
        }
    }

    private static void WriteSparse(string root)
    {
        WriteFile($"{root}far.bin", []);
        NtfsNative.SetSparse($"{root}far.bin");
        Files.FlushWrite($"{root}far.bin", fs => Files.WriteAt(fs, 10 << 20, Seeded.Bytes(100000, 31)));
        WriteFile($"{root}ranges.bin", Seeded.Bytes(1000000, 32));
        NtfsNative.SetSparse($"{root}ranges.bin");
        NtfsNative.ZeroData($"{root}ranges.bin", 65536, 262144);
        NtfsNative.ZeroData($"{root}ranges.bin", 600000, 131072);
        WriteFile($"{root}allhole.bin", []);
        NtfsNative.SetSparse($"{root}allhole.bin");
        Files.FlushWrite($"{root}allhole.bin", fs => fs.SetLength(5 << 20));
    }

    private void WriteCompressed(string root)
    {
        Directory.CreateDirectory($"{root}dir");
        if (!Optional(@"compression on compressed\dir", () => NtfsNative.SetCompression($"{root}dir", 1)))
        {
            return;
        }

        WriteFile($@"{root}dir\text.txt", Text(1000000));                   // compresses well
        WriteFile($@"{root}dir\random.bin", Seeded.Bytes(200000, 41));       // does not compress
        using (var mixed = new MemoryStream())
        {
            for (var i = 0; i <= 7; i++)
            {
                mixed.Write(Seeded.Bytes(32768, 42 + i));
                mixed.Write(new byte[32768]);
            }

            WriteFile($@"{root}dir\mixed.bin", mixed.ToArray());
        }

        WriteFile($@"{root}dir\small.txt", Seeded.Ascii("small compressed file"));
        WriteFile($@"{root}dir\unit-plus-one.txt", Text(16 * _clusterSize + 1));
        WriteFile($@"{root}dir\rewritten.txt", Text(300000));
        Files.FlushWrite($@"{root}dir\rewritten.txt", fs => Files.WriteAt(fs, 100000, Seeded.Bytes(70000, 50)));
        WriteFile($@"{root}dir\sparse-compressed.bin", Text(500000));
        Optional("sparse compressed file", () =>
        {
            NtfsNative.SetSparse($@"{root}dir\sparse-compressed.bin");
            NtfsNative.ZeroData($@"{root}dir\sparse-compressed.bin", 131072, 131072);
        });
        // A file compressed on its own, outside the compressed directory.
        WriteFile($"{root}single.txt", Text(200000));
        NtfsNative.SetCompression($"{root}single.txt", 1);
    }

    private void WriteWof(string root)
    {
        foreach (var algorithm in new[] { "XPRESS4K", "XPRESS8K", "XPRESS16K", "LZX" })
        {
            var file = $"{root}{algorithm.ToLowerInvariant()}.txt";
            WriteFile(file, Text(400000));
            OptionalTool($"compact /exe:{algorithm}", "compact.exe", "/c", $"/exe:{algorithm}", file);
        }

        WriteFile($"{root}random.bin", Seeded.Bytes(100000, 51));
        OptionalTool("compact /exe on incompressible data", "compact.exe", "/c", "/exe:XPRESS4K", $"{root}random.bin");
    }

    private static void WriteAds(string root)
    {
        Directory.CreateDirectory($"{root}dir");
        WriteFile($"{root}host.bin", Seeded.Bytes(5000, 61));
        var seed = 62;
        foreach (var size in new[] { 0, 1, 200, 700, 1000, 5000, 300000 })
        {
            WriteStream($"{root}host.bin", $"s{size}", Seeded.Bytes(size, seed++));
        }

        WriteFile($"{root}tiny.txt", Seeded.Ascii("resident host"));
        WriteStream($"{root}tiny.txt", "note", Seeded.Ascii("stream of a resident file"));
        WriteStream($"{root}tiny.txt", "æøå", Seeded.Ascii("unicode stream name"));
        WriteStream($"{root}dir", "on-a-directory", Seeded.Bytes(3000, 70));
        WriteFile($"{root}empty-main.bin", []);
        WriteStream($"{root}empty-main.bin", "only", Seeded.Bytes(40000, 71));
    }

    private void WriteHardLinks(string root)
    {
        // One file with three names in two directories. After a flush it is written and given a creation time through different names, so
        // the copies of its size and times in the other names' index entries go stale.
        Files.Directories($"{root}h", $@"{root}h\one", $@"{root}h\two");
        WriteFile($@"{root}h\one\file.bin", Seeded.Bytes(70000, 91));
        WriteFile($@"{root}h\one\alone.bin", Seeded.Bytes(5000, 92));
        FileNative.HardLink($@"{root}h\two\link.bin", $@"{root}h\one\file.bin");
        FileNative.HardLink($@"{root}h\one\same-dir.bin", $@"{root}h\one\file.bin");
        FlushVolume();
        Sleep(3);
        Files.FlushWrite($@"{root}h\two\link.bin", fs => Files.Append(fs, Seeded.Bytes(30000, 93)));
        Sleep(2);
        File.SetCreationTimeUtc($@"{root}h\one\same-dir.bin", new DateTime(2001, 2, 3, 4, 5, 6, DateTimeKind.Utc));
        Sleep(2);
        Files.FlushWrite($@"{root}h\one\alone.bin", fs => fs.SetLength(4000));
    }

    private void WriteLinks(string root)
    {
        Files.Directories($"{root}target", $@"{root}target\inner");
        WriteFile($@"{root}target\t.txt", Seeded.Ascii("link target"));
        foreach (var link in new[]
        {
            $"/J {root}junction {root}target", $"/D {root}dirsym target", $@"{root}filesym.txt target\t.txt",
            $@"{root}abssym.txt {root}target\t.txt", $"{root}broken.txt does-not-exist.txt",
        })
        {
            OptionalCmd($"mklink {link}", $"mklink {link}");
        }
    }

    private void WriteEfs(string root)
    {
        // cipher.exe makes the user's EFS certificate on first use. A step Windows refuses goes to the notes; the manifest's attributes show
        // which files ended up encrypted (0x4000).
        Files.Directories($"{root}e", $@"{root}e\dir", $"{root}p");
        WriteFile($@"{root}e\empty.bin", []);
        WriteFile($@"{root}e\small.txt", Seeded.Ascii("encrypted small file"));
        WriteFile($@"{root}e\three.bin", Seeded.Bytes(3 * _clusterSize + 123, 151));
        WriteFile($@"{root}e\big.bin", Seeded.Bytes(3000000, 152));
        WriteFile($@"{root}e\ads.bin", Seeded.Bytes(20000, 153));
        WriteStream($@"{root}e\ads.bin", "side", Seeded.Bytes(5000, 154));
        WriteFile($@"{root}e\undone.bin", Seeded.Bytes(50000, 155));
        WriteFile($@"{root}p\plain.bin", Seeded.Bytes(50000, 156));
        foreach (var file in new[] { "empty.bin", "small.txt", "three.bin", "big.bin", "ads.bin", "undone.bin" })
        {
            OptionalTool($@"cipher /e e\{file}", "cipher.exe", "/e", "/a", $@"{root}e\{file}");
        }

        OptionalTool(@"cipher /d e\undone.bin", "cipher.exe", "/d", "/a", $@"{root}e\undone.bin");
        OptionalTool(@"cipher /e e\dir", "cipher.exe", "/e", $@"{root}e\dir");
        WriteFile($@"{root}e\dir\inherited.bin", Seeded.Bytes(70000, 157));
        WriteFile($@"{root}e\dir\tiny.txt", Seeded.Ascii("inherited"));
    }

    private void WriteObjectIds(string root)
    {
        Directory.CreateDirectory($"{root}dir");
        for (var i = 1; i <= 3; i++)
        {
            WriteFile($"{root}file{i}.bin", Seeded.Bytes(1000 * i, 160 + i));
        }

        WriteFile($"{root}created.bin", Seeded.Bytes(2000, 165));
        WriteFile($"{root}none.bin", Seeded.Bytes(2000, 166));
        Optional("object ids set from seeds", () =>
        {
            FileNative.EnablePrivilege("SeRestorePrivilege");
            for (var i = 1; i <= 3; i++)
            {
                NtfsNative.SetObjectId($"{root}file{i}.bin", ObjectIdBytes(170 + i));
            }

            NtfsNative.SetObjectId($"{root}dir", ObjectIdBytes(175));
        });
        Optional("object id created by Windows", () => NtfsNative.CreateObjectId($"{root}created.bin"));
    }

    private void WriteShortNames(string root)
    {
        foreach (var name in new[]
        {
            "A long file name.txt", "LongFileName1.document", "LongFileName2.document", "name with spaces.txt", "SHORT.TXT", "lower.txt",
            "æbler og pærer.txt", "two.dots.in.name.txt",
        })
        {
            WriteFile($"{root}{name}", Seeded.Utf8(name));
        }

        Directory.CreateDirectory($"{root}A long directory name");
        WriteFile($@"{root}A long directory name\inside.txt", Seeded.Ascii("inside"));
        WriteFile($"{root}explicit long name.txt", Seeded.Ascii("explicit"));
        OptionalTool("fsutil file setshortname", "fsutil.exe", "file", "setshortname", $"{root}explicit long name.txt", "EXPLCT.TXT");
    }

    private void WriteCaseSensitive(string root)
    {
        Files.Directories($"{root}cs", $"{root}ci");
        if (Optional("setCaseSensitiveInfo", () => Tool("fsutil.exe", "file", "setCaseSensitiveInfo", $"{root}cs", "enable")))
        {
            foreach (var file in new[] { "Alpha.txt", "ALPHA.txt", "alpha.txt" })
            {
                WriteFile($@"{root}cs\{file}", Seeded.Ascii($"content of {file}"));
            }

            Files.Directories($@"{root}cs\Sub", $@"{root}cs\sub");
            WriteFile($@"{root}cs\Sub\x.txt", Seeded.Ascii("upper sub"));
            WriteFile($@"{root}cs\sub\x.txt", Seeded.Ascii("lower sub"));
        }

        WriteFile($@"{root}ci\Alpha.txt", Seeded.Ascii("case-insensitive control"));
    }

    private void WriteEa(string root)
    {
        Directory.CreateDirectory($"{root}dir");
        WriteFile($"{root}small.txt", Seeded.Ascii("small extended attributes"));
        WriteFile($"{root}large.bin", Seeded.Bytes(50000, 71));
        WriteFile($"{root}none.txt", Seeded.Ascii("no extended attributes"));
        WriteFile($"{root}need.txt", Seeded.Ascii("FILE_NEED_EA"));
        Optional("EA USER.ONE", () => FileNative.SetEa($"{root}small.txt", "USER.ONE", 0, Seeded.Bytes(10, 72)));
        Optional("EA USER.TWO", () => FileNative.SetEa($"{root}small.txt", "USER.TWO", 0, Seeded.Bytes(200, 73)));
        Optional("EA USER.BIG", () => FileNative.SetEa($"{root}large.bin", "USER.BIG", 0, Seeded.Bytes(4000, 74)));
        Optional("EA USER.HUGE", () => FileNative.SetEa($"{root}large.bin", "USER.HUGE", 0, Seeded.Bytes(40000, 75)));
        Optional("EA USER.DIR", () => FileNative.SetEa($"{root}dir", "USER.DIR", 0, Seeded.Bytes(64, 76)));
        Optional("EA USER.NEED", () => FileNative.SetEa($"{root}need.txt", "USER.NEED", 0x80, Seeded.Bytes(16, 77)));
    }

    private void WriteSecurity(string root)
    {
        Files.Directories($"{root}protected", $"{root}inherit");
        foreach (var file in new[] { "grant.txt", "deny.txt", "owner.txt" })
        {
            WriteFile($"{root}{file}", Seeded.Ascii(file));
        }

        OptionalTool("icacls grant", "icacls.exe", $"{root}grant.txt", "/grant", "*S-1-1-0:(R)");
        // Writes only: (W) would deny SYNCHRONIZE too, and the read-back could not open it.
        OptionalTool("icacls deny", "icacls.exe", $"{root}deny.txt", "/deny", "*S-1-5-32-545:(WD,AD)");
        OptionalTool("icacls setowner", "icacls.exe", $"{root}owner.txt", "/setowner", "*S-1-5-18");
        OptionalTool("icacls protected", "icacls.exe", $"{root}protected", "/inheritance:r", "/grant:r", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX");
        WriteFile($@"{root}protected\child.txt", Seeded.Ascii("inherits the protected ACL"));
        OptionalTool("icacls inherit", "icacls.exe", $"{root}inherit", "/grant", "*S-1-5-11:(OI)(CI)(M)");
        Directory.CreateDirectory($@"{root}inherit\sub");
        WriteFile($@"{root}inherit\sub\deep.txt", Seeded.Ascii("inherits two levels"));
        // 20 distinct descriptors: each grants a different well-known SID a different right.
        var n = 0;
        foreach (var sid in new[] { "S-1-1-0", "S-1-5-11", "S-1-5-32-545", "S-1-5-32-544", "S-1-5-18" })
        {
            foreach (var right in new[] { "R", "W", "RX", "M" })
            {
                var file = $"{root}distinct-{n:D2}.txt";
                WriteFile(file, Seeded.Ascii($"{sid} {right}"));
                OptionalTool($"icacls distinct {n}", "icacls.exe", file, "/inheritance:d", "/grant", $"*{sid}:({right})");
                n++;
            }
        }
    }

    private void WritePart(string part, string root)
    {
        switch (part)
        {
            case "plain": WritePlain(root); break;
            case "largedir": WriteLargeDir(root); break;
            case "frag": WriteFrag(root); break;
            case "sparse": WriteSparse(root); break;
            case "compressed": WriteCompressed(root); break;
            case "wof": WriteWof(root); break;
            case "ads": WriteAds(root); break;
            case "hardlinks": WriteHardLinks(root); break;
            case "links": WriteLinks(root); break;
            case "efs": WriteEfs(root); break;
            case "objid": WriteObjectIds(root); break;
            case "shortnames": WriteShortNames(root); break;
            case "casesens": WriteCaseSensitive(root); break;
            case "ea": WriteEa(root); break;
            case "security": WriteSecurity(root); break;
        }
    }

    // ---- scenarios ----

    private JsonArray? _oldState;

    /// <summary>The flush, sleep, read, flush, sleep that ends the first phase of a cut-off scenario.</summary>
    private void FlushedState(string root)
    {
        FlushVolume();
        Sleep(2);
        _oldState = Manifest(root);
        FlushVolume();
        Sleep(2);
    }

    private void Kitchen(string volumeRoot)
    {
        if (!FolderMode)
        {
            OptionalTool("8.3 names on the volume", "fsutil.exe", "8dot3name", "set", $"{Letter}:", "0");
            // The WOF filter is not attached to a volume mounted from an image, and compact /exe then says the file system does not
            // support compression.
            if (_parts.Contains("wof") && !ToolRunner.Run("fltmc.exe", ["instances", "-f", "wof"]).Lines.Any(l => Regex.IsMatch(l, $@"\s{Letter}:\s", RegexOptions.IgnoreCase)))
            {
                OptionalTool("WOF attached to the volume", "fltmc.exe", "attach", "wof", $"{Letter}:");
            }
        }

        foreach (var part in _parts)
        {
            var root = $@"{volumeRoot}{part}\";
            Directory.CreateDirectory(root);
            Step($"kitchen part {part} in {root}");
            if (!Optional($"kitchen part {part}", () => WritePart(part, root)))
            {
                Step($"kitchen part {part} incomplete (see the notes)");
            }
        }
    }

    private void Dedup(string root)
    {
        if (!RoleCmdlets.HasCommand("Enable-DedupVolume"))
        {
            throw new InvalidOperationException("The Data Deduplication role (FS-Data-Deduplication) is not installed.");
        }

        DedupContent.Write(root, WriteFile, WriteStream);
        var status = RoleCmdlets.Run($"""
            Enable-DedupVolume -Volume '{Letter}:' -UsageType Default | Out-Null
            Set-DedupVolume -Volume '{Letter}:' -MinimumFileAgeDays 0 | Out-Null
            Start-DedupJob -Volume '{Letter}:' -Type Optimization -Wait | Out-Null
            Get-DedupStatus -Volume '{Letter}:' | Format-List | Out-String
            """);
        Notes.Add("Dedup status: " + WhiteSpace().Replace(status, " ").Trim());
        // Written to after optimization: the file is partly recalled.
        Files.FlushWrite($@"{root}d\b.bin", fs => Files.WriteAt(fs, 8192, Seeded.Bytes(4096, 208)));
        Files.FlushWrite($@"{root}d\text1.txt", fs => Files.Append(fs, Seeded.Ascii("appended after optimization")));
    }

    private void DirtyData(string root)
    {
        Directory.CreateDirectory($"{root}d");
        WriteFile($@"{root}d\keep.bin", Seeded.Bytes(40000, 301));
        WriteFile($@"{root}d\append.bin", Seeded.Bytes(120000, 302));
        WriteFile($@"{root}d\overwrite.bin", Seeded.Bytes(200000, 303));
        WriteFile($@"{root}d\truncate.bin", Seeded.Bytes(300000, 304));
        WriteFile($@"{root}d\delete.bin", Seeded.Bytes(90000, 305));
        WriteFile($@"{root}d\rename.bin", Seeded.Bytes(70000, 306));
        WriteFile($@"{root}d\resident.txt", Seeded.Ascii("resident before the cut-off"));
        WriteFile($@"{root}d\sparse.bin", Seeded.Bytes(400000, 307));
        FlushedState(root);

        // Data forced to disk per file, metadata only in the log.
        Files.FlushWrite($@"{root}d\append.bin", fs => Files.Append(fs, Seeded.Bytes(80000, 311)));
        Files.FlushWrite($@"{root}d\overwrite.bin", fs => Files.WriteAt(fs, 70000, Seeded.Bytes(50000, 312)));
        Files.FlushWrite($@"{root}d\truncate.bin", fs => fs.SetLength(1000));
        Files.Delete($@"{root}d\delete.bin");
        File.Move($@"{root}d\rename.bin", $@"{root}d\renamed.bin");
        Files.FlushWrite($@"{root}d\new.bin", fs => fs.Write(Seeded.Bytes(150000, 313)));
        Files.FlushWrite($@"{root}d\new-resident.txt", fs => fs.Write(Seeded.Ascii("created after the flush")));
        Files.FlushWrite($@"{root}d\resident.txt", fs => Files.Append(fs, Seeded.Bytes(50000, 314)));
        NtfsNative.SetSparse($@"{root}d\sparse.bin");
        NtfsNative.ZeroData($@"{root}d\sparse.bin", 65536, 131072);
        ForceLog($@"{root}d\keep.bin");
        CopyWorkImage();
    }

    private void DirtyNames(string root)
    {
        Files.Directories($"{root}d", $@"{root}d\gone", $@"{root}d\full", $@"{root}d\stay", $"{root}big");
        WriteFile($@"{root}d\delete.bin", Seeded.Bytes(90000, 101));
        WriteFile($@"{root}d\rename.bin", Seeded.Bytes(70000, 102));
        WriteFile($@"{root}d\move.bin", Seeded.Bytes(60000, 103));
        WriteFile($@"{root}d\replace.bin", Seeded.Bytes(50000, 104));
        WriteFile($@"{root}d\keep.bin", Seeded.Bytes(40000, 105));
        WriteFile($@"{root}d\full\inner.txt", Seeded.Bytes(3000, 106));
        for (var i = 0; i <= 399; i++)
        {
            WriteFile($@"{root}big\old{i:D3}.txt", Seeded.Ascii($"old {i}"));
        }

        FlushedState(root);

        Files.Delete($@"{root}d\delete.bin");
        File.Move($@"{root}d\rename.bin", $@"{root}d\renamed.bin");
        File.Move($@"{root}d\move.bin", $@"{root}d\stay\moved.bin");
        Files.Delete($@"{root}d\replace.bin");
        WriteFile($@"{root}d\replace.bin", Seeded.Bytes(20000, 107));
        Directory.Delete($@"{root}d\gone");
        Directory.CreateDirectory($@"{root}d\made");
        WriteFile($@"{root}d\made\new.txt", Seeded.Bytes(2500, 108));
        Directory.Move($@"{root}d\full", $@"{root}d\full2");
        for (var i = 0; i <= 399; i += 2)
        {
            Files.Delete($@"{root}big\old{i:D3}.txt");
        }

        for (var i = 0; i <= 399; i++)
        {
            WriteFile($@"{root}big\new{i:D3}-with-a-longer-name.txt", Seeded.Ascii($"new {i}"));
        }

        Files.FlushWrite($@"{root}d\replace.bin", fs => fs.Flush(true));
        Files.FlushWrite($@"{root}d\keep.bin", fs => Files.Append(fs, Seeded.Bytes(1000, 109)));
        ForceLog($@"{root}d\keep.bin");
        CopyWorkImage();
    }

    private void DirtyMeta(string root)
    {
        Files.Directories($"{root}m", $@"{root}m\cs");
        for (var i = 1; i <= 10; i++)
        {
            WriteFile($@"{root}m\f{i:D2}.bin", Seeded.Bytes(5000 * i, 400 + i));
        }

        WriteFile($@"{root}m\A long name for a short one.txt", Seeded.Ascii("short name set later"));
        FlushedState(root);

        File.SetAttributes($@"{root}m\f01.bin", FileAttributes.Hidden | FileAttributes.ReadOnly);
        File.SetCreationTimeUtc($@"{root}m\f02.bin", new DateTime(2002, 3, 4, 5, 6, 7, DateTimeKind.Utc));
        File.SetLastWriteTimeUtc($@"{root}m\f02.bin", new DateTime(2003, 4, 5, 6, 7, 8, DateTimeKind.Utc));
        FileNative.HardLink($@"{root}m\f03-link.bin", $@"{root}m\f03.bin");
        WriteStream($@"{root}m\f04.bin", "added", Seeded.Bytes(3000, 411));
        Optional("EA on f05", () => FileNative.SetEa($@"{root}m\f05.bin", "USER.LATE", 0, Seeded.Bytes(100, 412)));
        OptionalCmd("mklink after the flush", $@"mklink {root}m\link.txt f06.bin");
        Optional("object id after the flush", () => NtfsNative.SetObjectId($@"{root}m\f07.bin", ObjectIdBytes(413)));
        OptionalTool("short name after the flush", "fsutil.exe", "file", "setshortname", $@"{root}m\A long name for a short one.txt", "LATE.TXT");
        OptionalTool("icacls after the flush", "icacls.exe", $@"{root}m\f08.bin", "/grant", "*S-1-1-0:(R)");
        Optional("compression after the flush", () => NtfsNative.SetCompression($@"{root}m\f09.bin", 1));
        NtfsNative.SetSparse($@"{root}m\f10.bin");
        OptionalTool("case sensitivity after the flush", "fsutil.exe", "file", "setCaseSensitiveInfo", $@"{root}m\cs", "enable");
        ForceLog($@"{root}m\last.bin");
        CopyWorkImage();
    }

    [GeneratedRegex(@"\s+")]
    private static partial Regex WhiteSpace();

    [GeneratedRegex(@"Bytes Per Cluster\s*:\s*([0-9,.]+)", RegexOptions.IgnoreCase)]
    private static partial Regex BytesPerCluster();

    [GeneratedRegex(@"Bytes Per FileRecord Segment\s*:\s*([0-9,.]+)", RegexOptions.IgnoreCase)]
    private static partial Regex BytesPerFileRecord();

    private static int ParseNumber(string text) => int.Parse(text.Replace(",", "", StringComparison.Ordinal).Replace(".", "", StringComparison.Ordinal), CultureInfo.InvariantCulture);

    // ---- the build ----

    public string Build()
    {
        Step($"start {_scenario} on {Environment.MachineName}");
        FolderMode = _folder.Length > 0;
        var extension = Dirty || Readback ? ".vhd" : ".vhdx";
        Image = Path.Combine(WorkDir, Name + extension);
        Work = Dirty ? Path.Combine(WorkDir, Name + ".work" + extension) : Image;
        var manifestPath = Path.Combine(WorkDir, Name + ".manifest.json");
        if (FolderMode && (Dirty || Readback))
        {
            throw new UsageException($"--folder takes the clean scenarios only, not {_scenario}.");
        }

        if (Readback && !File.Exists(Path.Combine(WorkDir, _source)))
        {
            throw new FileNotFoundException($"{Path.Combine(WorkDir, _source)} (the gzipped copy to read back) is missing.");
        }

        string[] existingFiles = FolderMode ? [manifestPath] : [Image, Work, manifestPath];
        foreach (var existing in existingFiles)
        {
            if (File.Exists(existing))
            {
                throw new IOException($"{existing} already exists; refusing to overwrite.");
            }
        }

        var driver = DriverVersion("ntfs.sys");
        var osName = OsName();
        string root;
        VirtualDisk? disk = null;
        JsonArray entries;
        string ntfsInfo;
        string? volumeSerial = null;

        if (FolderMode)
        {
            root = Path.GetFullPath(_folder).TrimEnd('\\') + "\\";
            if (Directory.EnumerateFileSystemEntries(root).Any())
            {
                throw new IOException($"{root} is not empty.");
            }

            // fsutil needs an elevated prompt; without one the default cluster size is assumed.
            var info = ToolRunner.Run("fsutil.exe", ["fsinfo", "ntfsinfo", root[..2]]).Output;
            if (BytesPerCluster().Match(info) is { Success: true } match)
            {
                _clusterSize = ParseNumber(match.Groups[1].Value);
            }

            Notes.Add($"Folder mode: written into {root} without an image.");
        }
        else if (Readback)
        {
            VhdFooter.ExpandRawToVhd(Path.Combine(WorkDir, _source), Image);
            Step($"expanded {_source} to {Image}");
        }
        else
        {
            // Windows formats no cluster smaller than the physical sector, and a .vhdx has 4096-byte ones by default (a .vhd has 512).
            var physical = extension == ".vhdx" && _clusterSize < 4096 ? 512u : 0u;
            CreateImage(Work, _sizeMB, Dirty, physical);
            if (physical != 0)
            {
                Step("physical sector size set to 512");
            }
        }

        try
        {
            if (!FolderMode)
            {
                disk = VirtualDisk.Attach(Work);
                if (Readback)
                {
                    // The copy is mounted writable: NTFS replays its log at the mount.
                    Letter = StorageCim.MountExisting(disk.DiskNumber);
                    _clusterSize = FileNative.ClusterSize(Letter.Value);
                    Step($"mounted {Letter}: (source {_source})");
                }
                else
                {
                    StorageCim.InitializeGpt(disk.DiskNumber);
                    Letter = StorageCim.CreatePartitionWithLetter(disk.DiskNumber);
                    var extra = _largeFrs ? new Dictionary<string, object?> { ["UseLargeFRS"] = true } : null;
                    StorageCim.Format(Letter.Value, "NTFS", Name[..Math.Min(32, Name.Length)], _clusterSize, extra);
                    Step($"formatted {Letter}: ({_clusterSize}-byte clusters{(_largeFrs ? ", large file records" : "")})");
                }

                root = $@"{Letter}:\";
            }
            else
            {
                root = Path.GetFullPath(_folder).TrimEnd('\\') + "\\";
            }

            switch (_scenario)
            {
                case "kitchen": Kitchen(root); break;
                case "dedup": Dedup(root); break;
                case "dirtydata": DirtyData(root); break;
                case "dirtynames": DirtyNames(root); break;
                case "dirtymeta": DirtyMeta(root); break;
                case "readback": break; // nothing is written: the manifest is what Windows reads after its own replay
            }

            Step("content written");
            if (!Dirty && !Readback)
            {
                FlushVolume();
            }

            Step("volume flushed");
            entries = Manifest(root);
            Step($"manifest read back: {entries.Count} entries");
            ntfsInfo = ToolRunner.Run("fsutil.exe", ["fsinfo", "ntfsinfo", FolderMode ? root[..2] : $"{Letter}:"]).Output.Trim();
            if (!FolderMode)
            {
                volumeSerial = $"0x{FileNative.VolumeSerial(root):X8}";
            }

            if (Dirty && !Copied)
            {
                CopyWorkImage();
            }
        }
        finally
        {
            disk?.Dispose();
            if (Dirty)
            {
                try { File.Delete(Work); } catch (IOException) { }
            }
        }

        var recordSize = BytesPerFileRecord().Match(ntfsInfo) is { Success: true } record ? ParseNumber(record.Groups[1].Value) : (int?)null;
        var manifest = new JsonObject
        {
            ["name"] = Name,
            ["scenario"] = _scenario,
            ["image"] = FolderMode ? null : Path.GetFileName(Image),
            ["imageSha256"] = FolderMode ? null : Seeded.FileSha(Image),
            ["imageLength"] = FolderMode ? null : new FileInfo(Image).Length,
            ["builtOn"] = Environment.MachineName,
            ["os"] = osName,
            ["ntfsDriver"] = driver,
            ["clusterSize"] = _clusterSize,
            ["bytesPerFileRecord"] = recordSize,
            ["volumeSerial"] = volumeSerial,
            ["ntfsInfo"] = ntfsInfo,
            ["notes"] = Strings(Notes),
            ["entries"] = entries,
        };
        if (Dirty)
        {
            manifest["before"] = _oldState;
            manifest["note"] = "entries = what Windows showed right after the copy (not flushed); before = the last flushed state. Compare a replay with the -readback manifest.";
        }

        if (Readback)
        {
            manifest["source"] = _source;
            manifest["note"] = "entries = the content Windows reads after mounting the cut-off copy writable (its own log replay); nothing was written to the volume.";
        }

        WriteJson(manifestPath, manifest);
        var shown = FolderMode ? root : Image;
        Step($"DONE {shown} {manifestPath}");
        return $"DONE {shown} {manifestPath}";
    }
}
