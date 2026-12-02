using System.Globalization;
using System.Text;
using System.Text.Json.Nodes;
using LabFixtures.Content;
using LabFixtures.Native;
using LabFixtures.Processes;

namespace LabFixtures.ReFs;

/// <summary>
/// The fixture scenarios: ports of the tools\fixtures builders of the ReFS repository, byte for byte in what they write. Side files
/// the tests read go next to the manifest as &lt;Name&gt;.&lt;suffix&gt;.json.
/// </summary>
internal sealed partial class ReFsBuilder
{
    // The generators of New-ReFsFixture.ps1: seeded random data in 1 MiB steps, text whose 64 KiB blocks each start with their number, a
    // 256-byte pattern repeated, and random blocks alternating with zero blocks.

    private static void RandomFile(string file, long bytes, int seed)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var rng = new Random(seed);
        var buffer = new byte[(int)Math.Min(bytes, 1 << 20)];
        var left = bytes;
        using var stream = File.Create(file);
        while (left > 0)
        {
            rng.NextBytes(buffer);
            var n = (int)Math.Min(left, buffer.Length);
            stream.Write(buffer, 0, n);
            left -= n;
        }
    }

    private static void TextFile(string file, long bytes)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var sb = new StringBuilder();
        for (var n = 0; sb.Length < 65536; n++)
        {
            sb.AppendFormat(CultureInfo.InvariantCulture, "The quick brown fox jumps over the lazy dog. ReFS compression test line {0:D8}{1}", n, "\r\n");
        }

        var block = Encoding.ASCII.GetBytes(sb.ToString(0, 65536));
        var buffer = new byte[bytes];
        var index = 0;
        for (long offset = 0; offset < bytes; offset += block.Length)
        {
            var take = (int)Math.Min(block.Length, bytes - offset);
            Array.Copy(block, 0, buffer, offset, take);
            var stamp = Encoding.ASCII.GetBytes((index++).ToString("D8", CultureInfo.InvariantCulture));       // makes every 64 KiB block unique
            Array.Copy(stamp, 0, buffer, offset, Math.Min(stamp.Length, take));
        }

        Files.WriteAllBytes(file, buffer);
    }

    private static void PatternFile(string file, long bytes, int seed)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var buffer = new byte[bytes];
        var pattern = new byte[256];
        new Random(seed).NextBytes(pattern);
        Array.Copy(pattern, 0, buffer, 0, (int)Math.Min(256, bytes));
        for (long filled = 256; filled < bytes; filled *= 2)
        {
            Array.Copy(buffer, 0, buffer, filled, (int)Math.Min(filled, bytes - filled));
        }

        Files.WriteAllBytes(file, buffer);
    }

    private static void MixedFile(string file, int block, int pairs, int seed)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var rng = new Random(seed);
        var random = new byte[block];
        var zero = new byte[block];
        using var stream = File.Create(file);
        for (var i = 0; i < pairs; i++)
        {
            rng.NextBytes(random);
            stream.Write(random);
            stream.Write(zero);
        }
    }

    /// <summary>One compression test set; <paramref name="chunk"/> is the effective compression chunk size (the cluster size when none was given).</summary>
    private void CompressibleSet(string dir, int seed, int chunk)
    {
        Directory.CreateDirectory(dir);
        foreach (var size in new[] { 100, 1000, 4096, 4097, 65536, 1 << 20, 8 << 20 })
        {
            TextFile($@"{dir}\text{size}.txt", size);
        }

        PatternFile($@"{dir}\pattern1m.bin", 1 << 20, seed);
        PatternFile($@"{dir}\pattern10m.bin", 10 << 20, seed + 1);
        Files.WriteAllBytes($@"{dir}\zeros1m.bin", new byte[1 << 20]);                    // explicit zeros (not sparse)
        RandomFile($@"{dir}\random1m.bin", 1 << 20, seed + 2);                            // incompressible
        MixedFile($@"{dir}\mixed.bin", 256 << 10, 8, seed + 3);                           // compressible and incompressible chunks interleaved
        foreach (var delta in new[] { -1, 0, 1 })
        {
            TextFile($@"{dir}\chunk_text_{chunk + delta}.txt", chunk + delta);           // around the compression chunk size
        }

        foreach (var multiple in new[] { 2, 3 })
        {
            TextFile($@"{dir}\chunk_x{multiple}.txt", (long)chunk * multiple);
        }

        TextFile($@"{dir}\big50m.txt", 50 << 20);                                         // spans several containers
        WriteFile($@"{dir}\ads.txt", Seeded.Ascii("main"));
        WriteNamedStream($@"{dir}\ads.txt", "small", Seeded.Ascii("hello ads"));
        TextFile($@"{dir}\ads_source.txt", 200000);
        WriteNamedStream($@"{dir}\ads.txt", "large", File.ReadAllBytes($@"{dir}\ads_source.txt"));
    }

    /// <summary>New-ReFsFixture.ps1's testdata\ tree, byte for byte.</summary>
    private void Fixture(string root, char letter)
    {
        var t = $"{root}testdata";
        Directory.CreateDirectory(t);

        // Sizes around cluster and page boundaries, empty and tiny files.
        foreach (var size in new[] { 0, 1, 100, 4095, 4096, 4097, 16383, 16384, 16385, 65536, 70001, 1 << 20, 10 << 20 })
        {
            RandomFile($@"{t}\sizes\f{size}.bin", size, size);
        }

        RandomFile($@"{t}\big\hundred_mb.bin", 100 << 20, 1);
        File.Copy($@"{t}\big\hundred_mb.bin", $@"{t}\big\clone.bin");      // a block clone where CopyFile clones on ReFS

        // A sparse file with three written islands.
        Directory.CreateDirectory($@"{t}\sparse");
        var sparse = $@"{t}\sparse\sparse.bin";
        Tool("fsutil", "file", "createnew", sparse, "1073741824");
        Tool("fsutil", "sparse", "setflag", sparse);
        Tool("fsutil", "sparse", "setrange", sparse, "0", "1073741824");
        using (var fs = new FileStream(sparse, FileMode.Open, FileAccess.Write))
        {
            var rng = new Random(7);
            var block = new byte[65536];
            foreach (var offset in new[] { 0L, 300L << 20, 900L << 20 })
            {
                rng.NextBytes(block);
                Files.WriteAt(fs, offset, block);
            }
        }

        // Many files in one directory (a multi-level tree) and a deep path.
        Directory.CreateDirectory($@"{t}\many");
        for (var i = 1; i <= 6000; i++)
        {
            var file = $"f{i:D4}.txt";
            WriteFile($@"{t}\many\{file}", Seeded.Ascii(file));
        }

        var deep = $@"{t}\deep";
        for (var i = 1; i <= 20; i++)
        {
            deep = $@"{deep}\d{i}";
        }

        Directory.CreateDirectory(deep);
        WriteFile($@"{deep}\leaf.txt", Line("leaf"));

        // Names: long, Unicode, case, files and folders.
        Directory.CreateDirectory($@"{t}\names");
        WriteFile($@"{t}\names\{new string('n', 200)}.txt", Line("long"));
        WriteFile($"{t}\\names\\æøå ünï.txt", Line("unicode"));
        WriteFile($@"{t}\names\MiXeD.Txt", Line("mixed"));
        Files.Directories($@"{t}\names\Zeta folder", $@"{t}\names\alpha folder");
        WriteFile($@"{t}\names\middle file.txt", Line("middle"));

        // Alternate streams: a small (inline) and a large one; the large one holds big_ads_source.bin's bytes.
        Directory.CreateDirectory($@"{t}\ads");
        WriteFile($@"{t}\ads\a.txt", Seeded.Ascii("main"));
        WriteNamedStream($@"{t}\ads\a.txt", "small", Seeded.Ascii("hello ads"));
        var big = new byte[100000];
        new Random(3).NextBytes(big);
        WriteFile($@"{t}\ads\big_ads_source.bin", big);
        WriteNamedStream($@"{t}\ads\a.txt", "large", big);

        // Links, attributes, timestamps, integrity.
        Directory.CreateDirectory($@"{t}\links");
        WriteFile($@"{t}\links\target.txt", Line("target"));
        FileNative.HardLink($@"{t}\links\hard.txt", $@"{t}\links\target.txt");
        Optional(@"symbolic link links\sym.txt", () => File.CreateSymbolicLink($@"{t}\links\sym.txt", $@"{t}\links\target.txt"));
        Directory.CreateDirectory($@"{t}\attrs");
        WriteFile($@"{t}\attrs\readonly.txt", Line("x"));
        File.SetAttributes($@"{t}\attrs\readonly.txt", File.GetAttributes($@"{t}\attrs\readonly.txt") | FileAttributes.ReadOnly);
        WriteFile($@"{t}\attrs\hidden.txt", Line("x"));
        File.SetAttributes($@"{t}\attrs\hidden.txt", FileAttributes.Hidden | FileAttributes.Archive);
        WriteFile($@"{t}\attrs\old.txt", Line("x"));
        File.SetCreationTimeUtc($@"{t}\attrs\old.txt", new DateTime(2000, 1, 1, 0, 0, 0, DateTimeKind.Utc));
        File.SetLastWriteTimeUtc($@"{t}\attrs\old.txt", new DateTime(2001, 2, 3, 4, 5, 6, DateTimeKind.Utc));
        WriteFile($@"{t}\attrs\integrity.bin", Line("integrity"));
        Optional(@"integrity on attrs\integrity.bin", () => FileNative.SetIntegrity($@"{t}\attrs\integrity.bin", true));

        // Larger files created in a directory with integrity on: their runs carry per-block checksums.
        Directory.CreateDirectory($@"{t}\integrity");
        Optional("large integrity files", () =>
        {
            FileNative.SetIntegrity($@"{t}\integrity", true);
            foreach (var size in new[] { 4097, 65536, 1 << 20, 10 << 20 })
            {
                RandomFile($@"{t}\integrity\i{size}.bin", size, 1000 + size);
            }

            Notes.Add("integrity files: " + string.Join("; ", new DirectoryInfo($@"{t}\integrity").GetFileSystemInfos().Select(f => $"{f.Name}={f.Attributes}")));
        });

        // Compression test content (deterministic, so a compressed and an uncompressed image hold the same bytes): one set before the
        // compression run, one after it, and a file of the first set partly rewritten at the end.
        var driveName = $"{letter}:";
        var effectiveChunk = _compressionChunkSize > 0 ? _compressionChunkSize : _clusterSize;
        CompressibleSet($@"{t}\compress_before", 5000, effectiveChunk);
        TextFile($@"{t}\compress_before\rewrite.txt", 1 << 20);
        Step("fixture: compress_before written");

        var log = new List<string> { $"requested: format={_compression} level={_compressionLevel} chunk={_compressionChunkSize} (effective chunk {effectiveChunk}), cluster={_clusterSize}" };
        log.Add("--- query before");
        log.AddRange(RefsUtilOutput("compression", "/q", driveName));
        if (_compression != "None")
        {
            if (_coldWaitMinutes > 0)
            {
                // Nothing may touch the volume meanwhile: reading or writing makes its containers "hot" again.
                Step($"waiting {_coldWaitMinutes} minutes so the data counts as cold before compressing");
                log.Add($"waited {_coldWaitMinutes} minutes before compressing");
                Thread.Sleep(TimeSpan.FromMinutes(_coldWaitMinutes));
            }

            var arguments = new List<string> { "compression", "/c", "/f", _compression };
            if (_compressionLevel > 0)
            {
                arguments.AddRange(["/e", _compressionLevel.ToString(CultureInfo.InvariantCulture)]);
            }

            if (_compressionChunkSize > 0)
            {
                arguments.AddRange(["/cs", _compressionChunkSize.ToString(CultureInfo.InvariantCulture)]);
            }

            arguments.Add(driveName);
            log.Add($"--- refsutil {string.Join(' ', arguments)}");
            log.AddRange(RefsUtilOutput([.. arguments]));
            if (_refsutilExit != 0)
            {
                Notes.Add($"WARNING: refsutil compression exited with {_refsutilExit}.");
            }

            // /c only starts a run: '/q' says "Volume compression is currently stopped." when it is idle. Two idle polls in a row are
            // required (the first may come before the run has started), for about 10 minutes at most.
            Sleep(10);
            var idle = 0;
            for (var i = 0; i < 120 && idle < 2; i++)
            {
                var state = string.Join("\n", RefsUtilOutput("compression", "/q", driveName));
                if (state.Contains("currently stopped", StringComparison.OrdinalIgnoreCase))
                {
                    idle++;
                }
                else
                {
                    idle = 0;
                    Sleep(5);
                }

                if (idle == 1)
                {
                    Sleep(5);
                }
            }

            if (idle < 2)
            {
                Notes.Add("WARNING: refsutil compression did not report idle within the wait limit; continued.");
            }

            FlushVolume();
            Step("fixture: compression run done");
        }

        var afterQuery = RefsUtilOutput("compression", "/q", driveName);
        log.Add("--- query after");
        log.AddRange(afterQuery);
        if (_compression != "None" && System.Text.RegularExpressions.Regex.IsMatch(string.Join("\n", afterQuery), @"Uncompressed size of compressed data:\s+0B", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
        {
            Notes.Add("WARNING: nothing was compressed; the data may not have been cold long enough (increase --cold-wait-minutes).");
        }

        CompressibleSet($@"{t}\compress_after", 6000, effectiveChunk);
        // Partly rewrite a compressed file: the middle overwritten and data appended, so compressed and uncompressed chunks coexist.
        using (var rewrite = new FileStream($@"{t}\compress_before\rewrite.txt", FileMode.Open, FileAccess.ReadWrite))
        {
            var patch = new byte[7000];
            new Random(77).NextBytes(patch);
            Files.WriteAt(rewrite, 300000, patch);
            Files.Append(rewrite, Seeded.Ascii(string.Concat(Enumerable.Repeat("appended after compression ", 5000))));
        }

        Notes.AddRange(log.Where(l => l.Trim().Length > 0).Select(l => $"compression: {l.Trim()}"));
    }

    private static JsonObject EaItem(string name, int flags, byte[] value) =>
        new() { ["name"] = name, ["flags"] = flags, ["value"] = Convert.ToBase64String(value) };

    /// <summary>
    /// New-ReFsEaFixture.ps1: extended attribute lists set with NtSetEaFile, and the size-limit cases. &lt;Name&gt;.ea.json: per path (relative
    /// to the root) the EAs in the order they were written; &lt;Name&gt;.ea-rejected.json: the limit cases refused.
    /// </summary>
    private void FixtureEa(string root)
    {
        static byte[] Text(string text) => Encoding.UTF8.GetBytes(text);
        var plan = new List<(string Path, List<(string Name, byte Flags, byte[] Value)> List)>
        {
            (@"ea\one.txt", [("TESTNAME", 0, Text("value"))]),
            (@"ea\several.txt", [("A1", 0, Text("x")), ("Longer.Name_2", 0, Text("hello world")), ("BIN", 0, Seeded.Bytes(256, 1)), ("mixedCase", 0, Text("case")), ("ZERO", 0, [0, 0, 0])]),
            (@"ea\need.txt", [("NEEDED", 0x80, Text("must understand"))]),
            (@"ea\big.bin", [("BIG1", 0, Seeded.Bytes(10000, 2)), ("BIG2", 0, Seeded.Bytes(30000, 3))]),
            (@"ea\longname.txt", [(new string('N', 200), 0, Text("long name"))]),
            (@"ea\folder", [("DIRATTR", 0, Text("on a directory"))]),
        };
        Files.Directories($"{root}ea", $@"{root}ea\folder");
        WriteFile($@"{root}ea\one.txt", Text("one"));
        WriteFile($@"{root}ea\several.txt", Text("several"));
        WriteFile($@"{root}ea\need.txt", Text("need"));
        WriteFile($@"{root}ea\longname.txt", Text("long"));
        WriteFile($@"{root}ea\plain.txt", Text("no eas"));                 // control: no EAs
        WriteFile($@"{root}ea\big.bin", Seeded.Bytes(300000, 9));

        var expected = new JsonObject();
        foreach (var (relative, list) in plan)
        {
            var status = ReFsNative.TrySetEaList($"{root}{relative}", list);
            if (status != 0)
            {
                throw new IOException($"NtSetEaFile failed for {relative}: 0x{status:X8}");
            }

            expected[relative] = JsonList(list.Select(e => (JsonNode?)EaItem(e.Name, e.Flags, e.Value)));
        }

        // The list of one.txt replaced (the old list must be gone).
        var replaced = ReFsNative.TrySetEaList($@"{root}ea\one.txt", [("TESTNAME", 0, Text("changed")), ("SECOND", 0, Text("2nd"))]);
        if (replaced != 0)
        {
            throw new IOException($@"NtSetEaFile failed for ea\one.txt: 0x{replaced:X8}");
        }

        expected[@"ea\one.txt"] = new JsonArray(EaItem("TESTNAME", 0, Text("changed")), EaItem("SECOND", 0, Text("2nd")));
        expected[@"ea\plain.txt"] = new JsonArray();

        // Size limits. The driver rejects lists whose packed size, the sum of (name length + value length + 5) over all entries, exceeds
        // 0xFFFB = 65531 (STATUS_EA_TOO_LARGE). A case set in batches stops at the first refused batch.
        var rejected = new JsonObject();
        void LimitCase(string relative, List<(string Name, byte[] Value)> items, int batch)
        {
            File.Create($"{root}{relative}").Dispose();
            var status = 0;
            for (var i = 0; i < items.Count && status == 0; i += batch)
            {
                status = ReFsNative.TrySetEaList($"{root}{relative}", items.Skip(i).Take(batch).Select(e => (e.Name, (byte)0, e.Value)).ToList());
            }

            if (status == 0)
            {
                expected[relative] = JsonList(items.Select(e => (JsonNode?)EaItem(e.Name, 0, e.Value)));
            }
            else
            {
                rejected[relative] = $"0x{status:X8}";
                expected[relative] = new JsonArray();          // reported as rejected; what a failed batch left behind is checked by the reader tests
                Notes.Add($"EA limit case {relative} rejected with 0x{status:X8}.");
            }
        }

        // One EA with packed size exactly 65531 (accepted by the driver's check) and one with 65532 (over).
        LimitCase(@"ea\limit_exact.bin", [("MAXVAL", Seeded.Bytes(65531 - 5 - 6, 11))], 1);
        LimitCase(@"ea\limit_over.bin", [("OVER", Seeded.Bytes(65532 - 5 - 4, 12))], 1);
        // Many tiny EAs: 5957 entries x (5 + 5 + 1) = 65527 packed, but about 95 KB unpacked (every entry is padded to 4 bytes).
        LimitCase(@"ea\limit_many.bin", Enumerable.Range(0, 5957).Select(i => ($"E{i:D4}", new[] { (byte)(i % 250 + 1) })).ToList(), 500);
        WriteSideJson("ea-rejected", rejected);
        WriteSideJson("ea", expected);
    }

    /// <summary>New-ReFsDevDriveFixture.ps1 (the Dev Drive format is in <see cref="Format"/>): a few seeded files on a cleanly flushed volume.</summary>
    private void FixtureDevDrive(string root, char letter)
    {
        var query = "";
        Optional("fsutil devdrv query", () => query = ToolRunner.Run("fsutil", ["devdrv", "query", $"{letter}:"]).Output.Trim());
        Notes.Add($"fsutil devdrv query: {string.Join("; ", query.Split('\n').Select(l => l.Trim()).Where(l => l.Length > 0))}");
        if (!System.Text.RegularExpressions.Regex.IsMatch(query, "developer volume|dev drive", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
        {
            Notes.Add("WARNING: fsutil did not report a developer volume; the image may not carry the marker.");
        }

        Files.Directories($"{root}src", $"{root}pkgs");
        for (var i = 1; i <= 20; i++)
        {
            WriteFile($@"{root}src\f{i}.bin", Seeded.Bytes(10000 * i, i));
        }

        File.WriteAllText($@"{root}pkgs\readme.txt", "dev drive fixture");
        FlushVolume();
        Sleep(3);
    }

    /// <summary>New-ReFsDirtyFixture.ps1: a flushed batch, then a batch without a flush and the copy at once. &lt;Name&gt;.dirty.json lists both.</summary>
    private void FixtureDirty(string root)
    {
        Files.Directories($"{root}flushed", $"{root}unflushed");
        var flushed = new List<string>();
        for (var i = 1; i <= 50; i++)
        {
            var file = $@"flushed\f{i}.txt";
            WriteFile($"{root}{file}", Seeded.Ascii($"flushed {i}"));
            flushed.Add(file);
        }

        FlushedState(root);

        var unflushed = new List<string>();
        for (var i = 1; i <= 300; i++)
        {
            var file = $@"unflushed\u{i}.bin";
            WriteFile($"{root}{file}", new byte[40000 + i]);
            unflushed.Add(file);
        }

        CopyWorkImage();
        WriteSideJson("dirty", new JsonObject { ["flushed"] = Strings(flushed), ["unflushed"] = Strings(unflushed) });
    }

    private static JsonObject Info(byte[] bytes) => new() { ["length"] = bytes.Length, ["sha256"] = Seeded.Sha(bytes) };

    private static JsonNode? Copy(JsonObject map, string key) => map[key]?.DeepClone();

    /// <summary>
    /// New-ReFsDirtyDataFixture.ps1: seeded files flushed, then appended, overwritten, truncated, deleted, renamed and created without a
    /// flush (and without per-file flushes), and the copy at once. &lt;Name&gt;.dirtydata.json: old and new content.
    /// </summary>
    private void FixtureDirtyData(string root)
    {
        Files.Directories($"{root}data", $"{root}new");
        var old = new JsonObject();
        var @new = new JsonObject();
        var content = new Dictionary<string, byte[]>();
        // appended, overwritten in the middle, truncated, deleted, renamed, untouched control
        foreach (var (file, size, seed) in new[] { (@"data\big_a.bin", 300000, 1), (@"data\big_b.bin", 300000, 2), (@"data\big_c.bin", 300000, 3), (@"data\del.bin", 100000, 4), (@"data\rn.bin", 50000, 5), (@"data\same.bin", 70000, 6) })
        {
            var bytes = Seeded.Bytes(size, seed);
            WriteFile($"{root}{file}", bytes);
            content[file] = bytes;
            old[file] = Info(bytes);
        }

        FlushedState(root);

        var append = Seeded.Bytes(100000, 11);
        using (var fs = new FileStream($@"{root}data\big_a.bin", FileMode.Append, FileAccess.Write))
        {
            fs.Write(append);
        }

        @new[@"data\big_a.bin"] = Info(Seeded.Join(content[@"data\big_a.bin"], append));

        var patch = Seeded.Bytes(50000, 12);
        using (var fs = new FileStream($@"{root}data\big_b.bin", FileMode.Open, FileAccess.Write))
        {
            Files.WriteAt(fs, 100000, patch);
        }

        var patched = (byte[])content[@"data\big_b.bin"].Clone();
        patch.CopyTo(patched, 100000);
        @new[@"data\big_b.bin"] = Info(patched);

        using (var fs = new FileStream($@"{root}data\big_c.bin", FileMode.Open, FileAccess.Write))
        {
            fs.SetLength(100000);
        }

        @new[@"data\big_c.bin"] = Info(content[@"data\big_c.bin"][..100000]);

        File.Delete($@"{root}data\del.bin");
        @new[@"data\del.bin"] = null;

        File.Move($@"{root}data\rn.bin", $@"{root}data\rn2.bin");
        @new[@"data\rn.bin"] = null;
        @new[@"data\rn2.bin"] = Copy(old, @"data\rn.bin");

        for (var i = 1; i <= 5; i++)
        {
            var bytes = Seeded.Bytes(200000 + i, 20 + i);
            WriteFile($@"{root}new\r{i}.bin", bytes);
            @new[$@"new\r{i}.bin"] = Info(bytes);
        }

        old[@"data\rn2.bin"] = null;
        for (var i = 1; i <= 5; i++)
        {
            old[$@"new\r{i}.bin"] = null;
        }

        CopyWorkImage();
        WriteSideJson("dirtydata", new JsonObject { ["old"] = old, ["new"] = @new });
    }

    /// <summary>
    /// New-ReFsDirtyExtentFixture.ps1: fragmented files, integrity-stream files and a directory; with --churn-operations a log that has
    /// wrapped first; then changes forced to disk per file and a directory move, and the copy at once. &lt;Name&gt;.dirtyextent.json: old and new.
    /// </summary>
    private void FixtureDirtyExtent(string root)
    {
        Files.Directories($"{root}frag", $"{root}integ", $"{root}src", $"{root}dst", $"{root}churn");
        var old = new JsonObject();
        var @new = new JsonObject();
        var content = new Dictionary<string, byte[]>();

        // Fragmented files: two files appended in turn in 64 KiB chunks give each a run per chunk.
        foreach (var file in new[] { @"frag\f1.bin", @"frag\f2.bin" })
        {
            WriteFile($"{root}{file}", []);
        }

        byte[] f1 = [], f2 = [];
        for (var i = 0; i < 16; i++)
        {
            var c1 = Seeded.Bytes(65536, 100 + i);
            var c2 = Seeded.Bytes(65536, 200 + i);
            Files.FlushWrite($@"{root}frag\f1.bin", fs => Files.Append(fs, c1));
            Files.FlushWrite($@"{root}frag\f2.bin", fs => Files.Append(fs, c2));
            f1 = Seeded.Join(f1, c1);
            f2 = Seeded.Join(f2, c2);
        }

        content[@"frag\f1.bin"] = f1;
        content[@"frag\f2.bin"] = f2;

        // Integrity-stream files (checksummed runs).
        foreach (var (file, size, seed) in new[] { (@"integ\i1.bin", 300000, 301), (@"integ\i2.bin", 200000, 302) })
        {
            var bytes = Seeded.Bytes(size, seed);
            WriteFile($"{root}{file}", bytes);
            FileNative.SetIntegrity($"{root}{file}", true);
            content[file] = bytes;
        }

        // A directory (with a file and a subdirectory) that is moved to another parent.
        Files.Directories($@"{root}src\mvdir", $@"{root}src\mvdir\inner");
        foreach (var (file, size, seed) in new[] { (@"src\mvdir\a.bin", 50000, 311), (@"src\mvdir\inner\b.bin", 70000, 312) })
        {
            var bytes = Seeded.Bytes(size, seed);
            WriteFile($"{root}{file}", bytes);
            content[file] = bytes;
        }

        foreach (var (key, bytes) in content)
        {
            old[key] = Info(bytes);
        }

        FlushVolume();
        Sleep(2);

        // Churn: create and delete small files; the volume's own checkpoints keep advancing the log until it wraps.
        for (var i = 0; i < _churnOperations; i++)
        {
            var path = $@"{root}churn\c{i % 500}.tmp";
            if (File.Exists(path))
            {
                File.Delete(path);
            }
            else
            {
                Files.WriteAllBytes(path, new byte[16]);
            }
        }

        if (_churnOperations > 0)
        {
            Notes.Add($@"Churn: {_churnOperations} create/delete operations in churn\ before the last flush.");
            Step($"churn of {_churnOperations} operations done");
            FlushVolume();
            Sleep(2);
        }

        _oldState = Manifest(root);
        FlushVolume();
        Sleep(2);

        // Phase 2, no volume flush: the middle of both fragmented files overwritten (runs split and rewritten) and data appended.
        foreach (var (file, seed) in new[] { (@"frag\f1.bin", 401), (@"frag\f2.bin", 402) })
        {
            var patch = Seeded.Bytes(150000, seed);
            var tail = Seeded.Bytes(90000, seed + 10);
            Files.FlushWrite($"{root}{file}", fs =>
            {
                Files.WriteAt(fs, 300000, patch);
                Files.Append(fs, tail);
            });
            var bytes = (byte[])content[file].Clone();
            patch.CopyTo(bytes, 300000);
            @new[file] = Info(Seeded.Join(bytes, tail));
        }

        // Integrity files: one overwritten in place, one appended.
        var patch1 = Seeded.Bytes(100000, 411);
        Files.FlushWrite($@"{root}integ\i1.bin", fs => Files.WriteAt(fs, 100000, patch1));
        var i1 = (byte[])content[@"integ\i1.bin"].Clone();
        patch1.CopyTo(i1, 100000);
        @new[@"integ\i1.bin"] = Info(i1);
        var tail2 = Seeded.Bytes(120000, 412);
        Files.FlushWrite($@"{root}integ\i2.bin", fs => Files.Append(fs, tail2));
        @new[@"integ\i2.bin"] = Info(Seeded.Join(content[@"integ\i2.bin"], tail2));

        // Directory move.
        Directory.Move($@"{root}src\mvdir", $@"{root}dst\mvdir");
        foreach (var rel in new[] { @"mvdir\a.bin", @"mvdir\inner\b.bin" })
        {
            @new[$@"src\{rel}"] = null;
            @new[$@"dst\{rel}"] = Copy(old, $@"src\{rel}");
            old[$@"dst\{rel}"] = null;
        }

        CopyWorkImage();
        WriteSideJson("dirtyextent", new JsonObject { ["old"] = old, ["new"] = @new });
    }

    /// <summary>
    /// New-ReFsDirtyStructureFixture.ps1: directories created, deleted and renamed, a file moved across directories and data forced to disk
    /// per file, without a volume flush, and the copy at once. &lt;Name&gt;.dirtystructure.json: old and new content.
    /// </summary>
    private void FixtureDirtyStructure(string root)
    {
        Files.Directories($"{root}a", $"{root}b", $@"{root}a\empty", $@"{root}b\dold");
        var old = new JsonObject();
        var @new = new JsonObject();
        var content = new Dictionary<string, byte[]>();
        // moved to b\, overwritten in place, appended, in a directory that is renamed, untouched control
        foreach (var (file, size, seed) in new[] { (@"a\mv.bin", 60000, 31), (@"a\ow.bin", 200000, 32), (@"a\ap.bin", 120000, 33), (@"b\dold\d.bin", 40000, 34), (@"a\same.bin", 30000, 35) })
        {
            var bytes = Seeded.Bytes(size, seed);
            WriteFile($"{root}{file}", bytes);
            content[file] = bytes;
            old[file] = Info(bytes);
        }

        FlushedState(root);

        Directory.CreateDirectory($@"{root}a\newdir");
        var created = Seeded.Bytes(150000, 41);
        Files.FlushWrite($@"{root}a\newdir\f.bin", fs => fs.Write(created));
        @new[@"a\newdir\f.bin"] = Info(created);
        old[@"a\newdir\f.bin"] = null;

        Directory.Delete($@"{root}a\empty");

        File.Move($@"{root}a\mv.bin", $@"{root}b\mv.bin");
        @new[@"a\mv.bin"] = null;
        @new[@"b\mv.bin"] = Copy(old, @"a\mv.bin");
        old[@"b\mv.bin"] = null;

        Directory.Move($@"{root}b\dold", $@"{root}b\dnew");
        @new[@"b\dold\d.bin"] = null;
        @new[@"b\dnew\d.bin"] = Copy(old, @"b\dold\d.bin");
        old[@"b\dnew\d.bin"] = null;

        var patch = Seeded.Bytes(50000, 42);
        Files.FlushWrite($@"{root}a\ow.bin", fs => Files.WriteAt(fs, 70000, patch));
        var ow = (byte[])content[@"a\ow.bin"].Clone();
        patch.CopyTo(ow, 70000);
        @new[@"a\ow.bin"] = Info(ow);

        var tail = Seeded.Bytes(80000, 43);
        Files.FlushWrite($@"{root}a\ap.bin", fs => Files.Append(fs, tail));
        @new[@"a\ap.bin"] = Info(Seeded.Join(content[@"a\ap.bin"], tail));

        @new[@"a\same.bin"] = Copy(old, @"a\same.bin");

        CopyWorkImage();
        WriteSideJson("dirtystructure", new JsonObject { ["old"] = old, ["new"] = @new });
    }
}
