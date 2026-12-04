using System.Diagnostics;
using System.Globalization;
using System.ServiceProcess;
using System.Text;
using System.Text.RegularExpressions;
using LabFixtures.Builder;
using LabFixtures.Content;
using LabFixtures.Native;
using LabFixtures.Processes;

namespace LabFixtures.ReFs;

/// <summary>The scenarios of the ReFS reader's own lab (the fixture ports are in ReFsFixtures.cs). <c>root</c> ends with a backslash.</summary>
internal sealed partial class ReFsBuilder
{
    private void WritePart(string part, string root, char letter)
    {
        switch (part)
        {
            case "plain": Plain(root); break;
            case "dirtyclonemore" or "clonemore": CloneMore(part, root, letter); break;
            case "efs": Efs(root); break;
            case "hardlinks": HardLinks(root); break;
            case "dirtynames": DirtyNames(root); break;
            case "rich": Rich(root); break;
            case "readback": break; // nothing is written: the manifest is what Windows reads after its own replay
            case "activity" or "dirtyactivity": ActivityRounds(root); break;
            case "upgrade": UpgradeContent(root); break;
            case "casesens": CaseSensitive(root); break;
            case "checksum": Checksum(root); break;
            case "dirtyextend": DirtyExtend(root); break;
            case "dirtytables": DirtyTables(root); break;
            case "dedup": Dedup(root); break;
            case "refsdedup": ReFsDedup(root, letter); break;
            case "dirtysnap": DirtySnap(root); break;
            case "dirtyfrag": DirtyFrag(root); break;
            case "dirtyintegrity": DirtyIntegrity(root); break;
            case "dirtyclone" or "clone": Clone(root); break;
            case "dirtyopen": DirtyOpen(root); break;
            case "dirtychurn": DirtyChurn(root); break;
            case "fixture": Fixture(root, letter); break;
            case "fixture-ea": FixtureEa(root); break;
            case "fixture-devdrive": FixtureDevDrive(root, letter); break;
            case "fixture-dirty": FixtureDirty(root); break;
            case "fixture-dirtydata": FixtureDirtyData(root); break;
            case "fixture-dirtyextent": FixtureDirtyExtent(root); break;
            case "fixture-dirtystructure": FixtureDirtyStructure(root); break;
            default: throw new InvalidOperationException($"No content for {part}.");
        }
    }

    private void Plain(string root)
    {
        Files.Directories($"{root}docs", $@"{root}docs\sub", $"{root}many", $"{root}empty");
        WriteFile($"{root}small.txt", Seeded.Utf8("small resident file"));
        WriteFile($@"{root}docs\medium.bin", Seeded.Bytes(200000, 11));
        WriteFile($@"{root}docs\sub\large.bin", Seeded.Bytes(3000000, 12));
        WriteFile($@"{root}docs\MiXeD Case.TXT", Seeded.Bytes(5000, 13));
        WriteFile($@"{root}docs\zero.bin", []);
        for (var i = 0; i <= 1999; i++)
        {
            WriteFile($@"{root}many\f{i:D4}.txt", Seeded.Ascii($"file {i}"));
        }

        WriteNamedStream($@"{root}docs\medium.bin", "small", Seeded.Ascii("alternate stream"));
        WriteNamedStream($@"{root}docs\medium.bin", "big", Seeded.Bytes(300000, 14), Seeded.Bytes(100000, 14));
        try
        {
            Tool("fsutil", "hardlink", "create", $@"{root}docs\link.bin", $@"{root}docs\medium.bin");
        }
        catch (IOException e)
        {
            Notes.Add($"Hard link not created: {e.Message.Trim()}");
        }
    }

    [GeneratedRegex(@"REFS Version\s*:\s*(\d+)\.(\d+)", RegexOptions.IgnoreCase)]
    private static partial Regex RefsVersion();

    /// <summary>
    /// Block clones the first clone scenarios do not make: into another directory, into and out of a named stream, and from a stream
    /// snapshot. 16 clusters each, so that a named stream stays within the 128 KiB that ReFS 3.1 to 3.10 allow. Steps Windows refuses are
    /// listed in the notes.
    /// </summary>
    private void CloneMore(string part, string root, char letter)
    {
        Files.Directories($"{root}a", $"{root}b");
        var size = 16 * _clusterSize;
        WriteFile($@"{root}a\source.bin", Seeded.Bytes(32 * _clusterSize, 111));
        WriteFile($@"{root}a\host.bin", Seeded.Bytes(3000, 112));
        WriteFile($@"{root}a\snapsrc.bin", Seeded.Bytes(size, 113));
        WriteFile($@"{root}b\same.bin", Seeded.Bytes(30000, 114));      // untouched control
        Optional(@"named stream a\host.bin:src", () =>
        {
            ReFsNative.SetLength($@"{root}a\host.bin:src", 0);
            var s = Seeded.Bytes(size, 115);
            WriteNamedStream($@"{root}a\host.bin", "src", s, s);
        });
        Optional(@"snapshot of a\snapsrc.bin", () => Notes.Add(Tool("refsutil", "streamsnapshot", "/c", "snap1", $@"{root}a\snapsrc.bin")));
        Optional(@"overwrite a\snapsrc.bin after the snapshot", () => Files.FlushWrite($@"{root}a\snapsrc.bin", fs => fs.Write(Seeded.Bytes(size, 116))));
        if (part == "dirtyclonemore")
        {
            FlushedState(root);
        }

        Optional("clone into another directory", () =>
        {
            ReFsNative.SetLength($@"{root}b\cross.bin", size);
            ReFsNative.DuplicateExtents($@"{root}a\source.bin", $@"{root}b\cross.bin", 8 * _clusterSize, 0, size);
        });
        // Below ReFS 3.10 a clone into a named stream crashes the driver (Server 2019 dump: bugcheck 0x149, null read at
        // ReFS!CmsStream::DuplicateExtents+0x95, target b\target.bin:ads; the 3.1 and 3.5 VMs crashed in the same run). 3.10 refuses
        // these clones with ERROR_NOT_SUPPORTED. So the stream and snapshot clones only run from 3.10 on.
        var match = RefsVersion().Match(ToolRunner.Run("fsutil", ["fsinfo", "refsinfo", $"{letter}:"]).Output);
        var refsVersion = match.Success ? new Version(int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture), int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture)) : new Version(0, 0);
        var streamClones = refsVersion >= new Version(3, 10);
        if (!streamClones)
        {
            Notes.Add($"Named-stream and snapshot clones skipped on ReFS {refsVersion} (they crash drivers below 3.10).");
        }
        else
        {
            Optional("clone into a named stream", () =>
            {
                ReFsNative.SetLength($@"{root}b\target.bin", 0);
                ReFsNative.SetLength($@"{root}b\target.bin:ads", size);
                ReFsNative.DuplicateExtents($@"{root}a\source.bin", $@"{root}b\target.bin:ads", 0, 0, size);
            });
            Optional("clone out of a named stream", () =>
            {
                ReFsNative.SetLength($@"{root}b\fromads.bin", size);
                ReFsNative.DuplicateExtents($@"{root}a\host.bin:src", $@"{root}b\fromads.bin", 0, 0, size);
            });
        }

        Optional("clone through FSCTL 0x983E8", () =>
        {
            ReFsNative.SetLength($@"{root}b\ex.bin", size);
            ReFsNative.DuplicateExtentsEx($@"{root}a\source.bin", $@"{root}b\ex.bin", 0, 0, size, 0);
        });
        // Forced to disk: written after the last volume flush.
        Files.FlushWrite($@"{root}b\movecluster.bin", fs => fs.Write(Seeded.Bytes(4 * _clusterSize, 117)));
        foreach (var (first, cluster, third) in new[] { (0L, 1L, 0u), (0L, 1L, 1u), (1L, 1L, 0u) })
        {
            var result = ReFsNative.DuplicateCluster($@"{root}b\movecluster.bin", first, cluster * _clusterSize, third);
            Notes.Add($@"FSCTL 0x9045C on b\movecluster.bin (u64 +0 = {first}, cluster {cluster}, u32 +0x18 = {third}): Win32 result {result}");
            if (result == 0)
            {
                break;
            }
        }

        if (streamClones)
        {
            Optional("clone out of a stream snapshot", () =>
            {
                ReFsNative.SetLength($@"{root}b\fromsnap.bin", size);
                ReFsNative.DuplicateExtents($@"{root}a\snapsrc.bin:snap1", $@"{root}b\fromsnap.bin", 0, 0, size);
            });
        }
    }

    private void Efs(string root)
    {
        // EFS on ReFS (the driver tests format version 3.11 for encryption). cipher.exe makes the user's EFS certificate on first use. A
        // step Windows refuses goes to the notes; the manifest's attributes show which files ended up encrypted (0x4000).
        Files.Directories($"{root}e", $@"{root}e\dir", $"{root}p");
        WriteFile($@"{root}e\empty.bin", []);
        WriteFile($@"{root}e\small.txt", Seeded.Ascii("encrypted small file"));
        WriteFile($@"{root}e\three.bin", Seeded.Bytes(3 * _clusterSize + 123, 151));
        WriteFile($@"{root}e\big.bin", Seeded.Bytes(3000000, 152));
        WriteFile($@"{root}e\ads.bin", Seeded.Bytes(20000, 153));
        WriteNamedStream($@"{root}e\ads.bin", "side", Seeded.Bytes(5000, 154));
        WriteFile($@"{root}e\undone.bin", Seeded.Bytes(50000, 155));
        WriteFile($@"{root}p\plain.bin", Seeded.Bytes(50000, 156));       // never encrypted (control)
        foreach (var file in new[] { "empty.bin", "small.txt", "three.bin", "big.bin", "ads.bin", "undone.bin" })
        {
            OptionalTool($@"cipher /e e\{file}", "cipher", "/e", "/a", $@"{root}e\{file}");
        }

        OptionalTool(@"cipher /d e\undone.bin", "cipher", "/d", "/a", $@"{root}e\undone.bin");
        // A directory marked encrypted: files created in it afterwards are encrypted as they are written.
        OptionalTool(@"cipher /e e\dir", "cipher", "/e", $@"{root}e\dir");
        WriteFile($@"{root}e\dir\inherited.bin", Seeded.Bytes(70000, 157));
        WriteFile($@"{root}e\dir\tiny.txt", Seeded.Ascii("inherited"));
        // Written again after encryption: the new data must be encrypted too.
        Files.FlushWrite($@"{root}e\three.bin", fs => Files.Append(fs, Seeded.Bytes(9000, 158)));
        Notes.Add("cipher /c: " + WhiteSpace().Replace(ToolRunner.Run("cipher", ["/c", $@"{root}e\small.txt"]).Output, " ").Trim());
    }

    private void HardLinks(string root)
    {
        // One file with three names in two directories. After a flush it is written and given a creation time through different names,
        // so any per-name copy of its times goes stale. The manifest records the times Windows reports.
        Files.Directories($"{root}h", $@"{root}h\one", $@"{root}h\two");
        WriteFile($@"{root}h\one\file.bin", Seeded.Bytes(70000, 91));
        WriteFile($@"{root}h\one\alone.bin", Seeded.Bytes(5000, 92));         // control without links
        try
        {
            Tool("fsutil", "hardlink", "create", $@"{root}h\two\link.bin", $@"{root}h\one\file.bin");
            Tool("fsutil", "hardlink", "create", $@"{root}h\one\same-dir.bin", $@"{root}h\one\file.bin");
        }
        catch (IOException e)
        {
            Notes.Add($"Hard link not created: {e.Message.Trim()}");
        }

        FlushVolume();
        Sleep(3);
        if (File.Exists($@"{root}h\two\link.bin"))
        {
            Files.FlushWrite($@"{root}h\two\link.bin", fs => Files.Append(fs, Seeded.Bytes(30000, 93)));
            Sleep(2);
            File.SetCreationTimeUtc($@"{root}h\one\same-dir.bin", new DateTime(2001, 2, 3, 4, 5, 6, DateTimeKind.Utc));
        }

        Sleep(2);
        Files.FlushWrite($@"{root}h\one\alone.bin", fs => fs.SetLength(4000));
    }

    private void DirtyNames(string root)
    {
        Files.Directories($"{root}d", $@"{root}d\gone", $@"{root}d\full", $@"{root}d\stay");
        WriteFile($@"{root}d\delete.bin", Seeded.Bytes(90000, 101));       // deleted
        WriteFile($@"{root}d\rename.bin", Seeded.Bytes(70000, 102));       // renamed in place
        WriteFile($@"{root}d\move.bin", Seeded.Bytes(60000, 103));         // moved to another directory
        WriteFile($@"{root}d\replace.bin", Seeded.Bytes(50000, 104));      // deleted and created again under the same name
        WriteFile($@"{root}d\keep.bin", Seeded.Bytes(40000, 105));         // untouched except for the last flush
        WriteFile($@"{root}d\full\inner.txt", Seeded.Bytes(3000, 106));    // its directory is renamed
        FlushedState(root);

        // Phase 2: name changes without a volume flush. The last step forces the log to disk through one file.
        Files.Delete($@"{root}d\delete.bin");
        File.Move($@"{root}d\rename.bin", $@"{root}d\renamed.bin");
        File.Move($@"{root}d\move.bin", $@"{root}d\stay\moved.bin");
        Files.Delete($@"{root}d\replace.bin");
        WriteFile($@"{root}d\replace.bin", Seeded.Bytes(20000, 107));
        Directory.Delete($@"{root}d\gone");
        Directory.CreateDirectory($@"{root}d\made");
        WriteFile($@"{root}d\made\new.txt", Seeded.Bytes(2500, 108));
        Directory.Move($@"{root}d\full", $@"{root}d\full2");
        Files.FlushWrite($@"{root}d\replace.bin", fs => fs.Flush(true));
        Files.FlushWrite($@"{root}d\made\new.txt", fs => fs.Flush(true));
        Files.FlushWrite($@"{root}d\keep.bin", fs => Files.Append(fs, Seeded.Bytes(1000, 109)));
    }

    private void Rich(string root)
    {
        Files.Directories($"{root}int", $"{root}cs", $"{root}links", $@"{root}links\target", $"{root}ea", $@"{root}ea\dir", $"{root}streams", $"{root}sparse");
        // Integrity switched on and off per file, before any data is written.
        foreach (var (file, on, seed) in new[] { ("on.bin", true, 61), ("off.bin", false, 62) })
        {
            var path = $@"{root}int\{file}";
            WriteFile(path, []);
            Optional($"Set-FileIntegrity {(on ? "True" : "False")} on {file}", () => FileNative.SetIntegrity(path, on));
            WriteFile(path, Seeded.Bytes(200000, seed));
        }

        WriteFile($@"{root}int\res.txt", Seeded.Ascii("small file"));
        Optional("Set-FileIntegrity on res.txt", () => FileNative.SetIntegrity($@"{root}int\res.txt", true));
        // A case-sensitive directory, where the version has them.
        if (Optional("setCaseSensitiveInfo", () => Tool("fsutil", "file", "setCaseSensitiveInfo", $"{root}cs", "enable")))
        {
            foreach (var file in new[] { "Alpha.txt", "ALPHA.txt", "alpha.txt" })
            {
                WriteFile($@"{root}cs\{file}", Seeded.Ascii($"content of {file}"));
            }
        }
        else
        {
            WriteFile($@"{root}cs\Alpha.txt", Seeded.Ascii("content of Alpha.txt"));
        }

        // Reparse points: a junction, a relative directory link, a relative and an absolute file link.
        WriteFile($@"{root}links\target\t.txt", Seeded.Ascii("link target"));
        foreach (var link in new[]
        {
            $@"/J {root}links\junction {root}links\target", $@"/D {root}links\dirsym target", $@"{root}links\filesym.txt target\t.txt",
            $@"{root}links\abssym.txt {root}links\target\t.txt",
        })
        {
            Optional($"mklink {link}", () => CheckCmd($"mklink {link}"));
        }

        // Extended attributes on files and on a directory.
        WriteFile($@"{root}ea\small.txt", Seeded.Ascii("small extended attributes"));
        WriteFile($@"{root}ea\large.bin", Seeded.Bytes(50000, 71));
        WriteFile($@"{root}ea\none.txt", Seeded.Ascii("no extended attributes"));
        Optional("EA USER.ONE", () => FileNative.SetEa($@"{root}ea\small.txt", "USER.ONE", 0, Seeded.Bytes(10, 72)));
        Optional("EA USER.TWO", () => FileNative.SetEa($@"{root}ea\small.txt", "USER.TWO", 0, Seeded.Bytes(200, 73)));
        Optional("EA USER.EMPTY", () => FileNative.SetEa($@"{root}ea\small.txt", "USER.EMPTY", 0, []));
        Optional("EA USER.BIG", () => FileNative.SetEa($@"{root}ea\large.bin", "USER.BIG", 0, Seeded.Bytes(4000, 74)));
        Optional("EA USER.HUGE", () => FileNative.SetEa($@"{root}ea\large.bin", "USER.HUGE", 0, Seeded.Bytes(40000, 75)));
        Optional("EA USER.DIR", () => FileNative.SetEa($@"{root}ea\dir", "USER.DIR", 0, Seeded.Bytes(64, 76)));
        // Alternate streams around the sizes where the layout changes (one row, chunk rows, the 128 KiB limit of older versions).
        WriteFile($@"{root}streams\host.bin", Seeded.Bytes(5000, 80));
        var seed2 = 81;
        foreach (var size in new[] { 1, 4072, 4073, 60000, 131072, 131073, 300000 })
        {
            WriteNamedStream($@"{root}streams\host.bin", $"s{size}", Seeded.Bytes(size, seed2++));
        }

        WriteFile($@"{root}streams\tiny.txt", Seeded.Ascii("resident host"));
        WriteNamedStream($@"{root}streams\tiny.txt", "note", Seeded.Ascii("stream of a resident file"));
        WriteNamedStream($@"{root}streams\tiny.txt", "mid", Seeded.Bytes(20000, 90));
        // A sparse file with data far from the start, and a file whose end was moved up without data.
        WriteFile($@"{root}sparse\sparse.bin", []);
        OptionalTool("sparse setflag", "fsutil", "sparse", "setflag", $@"{root}sparse\sparse.bin");
        Files.FlushWrite($@"{root}sparse\sparse.bin", fs => Files.WriteAt(fs, 10 << 20, Seeded.Bytes(100000, 91)));
        WriteFile($@"{root}sparse\grown.bin", Seeded.Bytes(30000, 92));
        Files.FlushWrite($@"{root}sparse\grown.bin", fs => fs.SetLength(2000000));
        OptionalTool("hardlink", "fsutil", "hardlink", "create", $@"{root}int\link.bin", $@"{root}int\on.bin");
    }

    /// <summary>
    /// forefst's recipe for its win11refs2tmillionsofactions images: Generate-FSActivity.ps1 (a third-party PowerShell script, copied to
    /// the work folder beforehand) with 1,000 and then 2,000 actions, then 100,000 files in one directory.
    /// </summary>
    private void ActivityRounds(string root)
    {
        var generator = Path.Combine(WorkDir, "Generate-FSActivity.ps1");
        if (!File.Exists(generator))
        {
            throw new FileNotFoundException($@"{generator} is missing (copy forefst's analysis\lab\Generate-FSActivity.ps1 there first).");
        }

        Directory.CreateDirectory($"{root}logs");
        foreach (var (dir, count, seed) in new[] { ("test", 1000, _churnSeed), ("test2", 2000, _churnSeed + 1) })
        {
            var result = ToolRunner.Run("powershell.exe", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", generator, "-RootDir", $"{root}{dir}",
                "-Count", count.ToString(CultureInfo.InvariantCulture), "-LogDir", $"{root}logs", "-Seed", seed.ToString(CultureInfo.InvariantCulture)]);
            if (result.ExitCode != 0)
            {
                throw new IOException($"Generate-FSActivity ({dir}) failed: {result.Output.Trim()}");
            }

            Step($"activity round {dir} ({count} actions, seed {seed}) done");
        }

        Directory.CreateDirectory($@"{root}hello\ciao");
        var content = Encoding.ASCII.GetBytes("content\r\n");   // Set-Content -Value 'content' of Windows PowerShell
        for (var i = 1; i <= 100000; i++)
        {
            WriteFile($@"{root}hello\ciao\ciao_{i:D6}.txt", content);
        }

        Step("mass creation done (100,000 files)");
        Notes.Add($@"Activity: Generate-FSActivity rounds test (1000, seed {_churnSeed}) and test2 (2000, seed {_churnSeed + 1}), then 100,000 files in hello\ciao; volume {_sizeMB} MB.");
    }

    private void UpgradeContent(string root)
    {
        // The content as this (newer) Windows reads it, before it writes anything of its own.
        _oldState = Manifest(root);
        var added = $"{root}upgraded-{Environment.MachineName}";
        Directory.CreateDirectory(added);
        WriteFile($@"{added}\note.txt", Seeded.Ascii($"written by {Environment.MachineName} after the upgrade"));
        WriteFile($@"{added}\data.bin", Seeded.Bytes(150000, 95));
        WriteNamedStream($@"{added}\data.bin", "ads", Seeded.Bytes(6000, 96));
    }

    private void CaseSensitive(string root)
    {
        Files.Directories($"{root}ci", $@"{root}ci\Sub", $"{root}cs", $"{root}cs-many", $"{root}cs-off");
        WriteFile($@"{root}ci\Mixed.txt", Seeded.Ascii("case-insensitive directory"));
        WriteFile($@"{root}ci\Sub\x.txt", Seeded.Ascii("x"));
        foreach (var directory in new[] { "cs", "cs-many", "cs-off" })
        {
            Notes.Add(Tool("fsutil", "file", "setCaseSensitiveInfo", $"{root}{directory}", "enable"));
        }

        foreach (var file in new[] { "Alpha.txt", "ALPHA.txt", "alpha.txt", "alphA.txt" })
        {
            WriteFile($@"{root}cs\{file}", Seeded.Ascii($"content of {file}"));
        }

        WriteFile($@"{root}cs\big.BIN", Seeded.Bytes(150000, 21));
        WriteFile($@"{root}cs\BIG.bin", Seeded.Bytes(150000, 22));
        foreach (var directory in new[] { "Dir", "DIR" })
        {
            Directory.CreateDirectory($@"{root}cs\{directory}");
            WriteFile($@"{root}cs\{directory}\f.txt", Seeded.Ascii($"in {directory}"));
        }

        // A directory created inside a case-sensitive one.
        Directory.CreateDirectory($@"{root}cs\Child");
        WriteFile($@"{root}cs\Child\a.TXT", Seeded.Ascii("a.TXT"));
        WriteFile($@"{root}cs\Child\A.txt", Seeded.Ascii("A.txt"));
        // Enough names for a multi-level tree, each in two spellings.
        for (var i = 0; i <= 1499; i++)
        {
            WriteFile($@"{root}cs-many\File{i:D4}.txt", Seeded.Ascii($"upper {i}"));
            WriteFile($@"{root}cs-many\file{i:D4}.txt", Seeded.Ascii($"lower {i}"));
        }

        // Enabled, then disabled again while it holds no case variants.
        WriteFile($@"{root}cs-off\Only.txt", Seeded.Ascii("only"));
        Notes.Add(Tool("fsutil", "file", "setCaseSensitiveInfo", $"{root}cs-off", "disable"));
    }

    private void Checksum(string root)
    {
        Directory.CreateDirectory($"{root}data");
        WriteFile($@"{root}data\res.txt", Seeded.Ascii("small checksummed file"));
        WriteFile($@"{root}data\mid.bin", Seeded.Bytes(200000, 31));
        WriteFile($@"{root}data\big.bin", Seeded.Bytes(3000000, 32));
        WriteFile($@"{root}data\tail.bin", Seeded.Bytes(70001, 33));   // ends inside a checksum block
        // Integrity switched off before any data is written.
        WriteFile($@"{root}data\noint.bin", []);
        FileNative.SetIntegrity($@"{root}data\noint.bin", false);
        WriteFile($@"{root}data\noint.bin", Seeded.Bytes(120000, 34));
        WriteNamedStream($@"{root}data\mid.bin", "small", Seeded.Ascii("alternate stream"));
        WriteNamedStream($@"{root}data\big.bin", "bigads", Seeded.Bytes(300000, 35), Seeded.Bytes(100000, 35));
        // Hard links and stream snapshots are optional: ReFS 3.1 and 3.4 refuse hard links, older refsutil has no snapshots.
        OptionalTool("hard link", "fsutil", "hardlink", "create", $@"{root}data\link.bin", $@"{root}data\mid.bin");
        FlushVolume();
        // Stream snapshots, then changes to the live streams (the manifest lists each snapshot as a stream of its file).
        Snapshot("streamsnapshot snap1", "snap1", $@"{root}data\big.bin");
        Files.FlushWrite($@"{root}data\big.bin", fs => Files.WriteAt(fs, 1000000, Seeded.Bytes(500000, 36)));
        Snapshot("streamsnapshot snap2", "snap2", $@"{root}data\big.bin");
        Files.FlushWrite($@"{root}data\big.bin", fs => Files.Append(fs, Seeded.Bytes(250000, 37)));
        Snapshot("streamsnapshot before-truncate", "before-truncate", $@"{root}data\tail.bin");
        Files.FlushWrite($@"{root}data\tail.bin", fs => fs.SetLength(30000));
    }

    private void DirtyExtend(string root)
    {
        Directory.CreateDirectory($"{root}a");
        WriteFile($@"{root}a\append.bin", Seeded.Bytes(120000, 41));      // data appended
        WriteFile($@"{root}a\grow.bin", Seeded.Bytes(50000, 42));         // end of file moved up without data
        WriteFile($@"{root}a\shrink.bin", Seeded.Bytes(400000, 43));      // truncated
        WriteFile($@"{root}a\resgrow.txt", Seeded.Bytes(100, 44));        // resident file made non-resident
        WriteFile($@"{root}a\same.bin", Seeded.Bytes(30000, 45));         // untouched control
        FlushedState(root);

        // Phase 2: per-file changes forced to disk, no volume flush.
        Files.FlushWrite($@"{root}a\append.bin", fs => Files.Append(fs, Seeded.Bytes(180000, 51)));
        Files.FlushWrite($@"{root}a\grow.bin", fs => fs.SetLength(900000));
        Files.FlushWrite($@"{root}a\shrink.bin", fs => fs.SetLength(123456));
        Files.FlushWrite($@"{root}a\resgrow.txt", fs => Files.Append(fs, Seeded.Bytes(300000, 52)));
        Files.FlushWrite($@"{root}a\new.bin", fs => fs.Write(Seeded.Bytes(250000, 53)));
    }

    private void DirtyTables(string root)
    {
        // Ways a stream may get its run table after the last checkpoint (aimed at a CreateTable under the 3.6-3.10 stream path, kind
        // 0x1C0, which no 3.10 log has shown: a new file there arrives as a row that already holds its table).
        Directory.CreateDirectory($"{root}t");
        WriteFile($@"{root}t\empty.bin", []);                              // empty file, first data after the flush
        WriteFile($@"{root}t\tiny.txt", Seeded.Bytes(60, 111));            // resident, grown past the resident limit
        WriteFile($@"{root}t\zeroed.bin", Seeded.Bytes(80000, 112));       // truncated to 0, then written again
        WriteFile($@"{root}t\host.bin", Seeded.Bytes(20000, 113));         // gets named streams after the flush
        WriteNamedStream($@"{root}t\host.bin", "grows", Seeded.Bytes(100, 114));   // resident stream made non-resident
        WriteFile($@"{root}t\sparse.bin", Seeded.Bytes(4096, 115));        // made sparse and extended
        WriteFile($@"{root}t\same.bin", Seeded.Bytes(30000, 116));         // untouched control
        FlushedState(root);

        // The named streams go through cmd (no FlushFileBuffers), so they come first; the flushed writes after them push the log to the
        // disk. No wait before the copy: the driver checkpoints within seconds and the log is then empty.
        WriteNamedStream($@"{root}t\host.bin", "grows", Seeded.Bytes(200000, 124), Seeded.Bytes(60000, 124));
        WriteNamedStream($@"{root}t\host.bin", "newbig", Seeded.Bytes(150000, 125), Seeded.Bytes(60000, 125));
        Files.FlushWrite($@"{root}t\empty.bin", fs => fs.Write(Seeded.Bytes(200000, 121)));
        Files.FlushWrite($@"{root}t\tiny.txt", fs => Files.Append(fs, Seeded.Bytes(150000, 122)));
        Files.FlushWrite($@"{root}t\zeroed.bin", fs => fs.SetLength(0));
        Files.FlushWrite($@"{root}t\zeroed.bin", fs => fs.Write(Seeded.Bytes(90000, 123)));
        OptionalTool("sparse.bin made sparse", "fsutil", "sparse", "setflag", $@"{root}t\sparse.bin");
        Files.FlushWrite($@"{root}t\sparse.bin", fs =>
        {
            fs.SetLength(10 << 20);
            Files.WriteAt(fs, 8 << 20, Seeded.Bytes(65536, 126));
        });
        Files.FlushWrite($@"{root}t\fresh.bin", fs => fs.Write(Seeded.Bytes(70000, 127)));
    }

    private void Dedup(string root)
    {
        // The Data Deduplication role (FS-Data-Deduplication): an optimization job turns the files into reparse points (0x80000013)
        // whose data is in the chunk store under System Volume Information\Dedup. Afterwards two optimized files are written to (an
        // overwrite inside, an append), which leaves them partly optimized.
        if (!RoleCmdlets.HasCommand("Enable-DedupVolume"))
        {
            throw new InvalidOperationException("The Data Deduplication role is not installed.");
        }

        DedupContent.Write(root, WriteFile, (path, stream, bytes) => WriteNamedStream(path, stream, bytes));
        FlushVolume();
        Notes.Add(RoleCmdlets.Run($"""
            Enable-DedupVolume -Volume '{Letter}:' -UsageType Default | Out-Null
            Set-DedupVolume -Volume '{Letter}:' -MinimumFileAgeDays 0 | Out-Null
            Start-DedupJob -Volume '{Letter}:' -Type Optimization -Wait | Out-Null
            $status = Get-DedupStatus -Volume '{Letter}:'
            "Dedup after optimization: $($status.OptimizedFilesCount) of $($status.InPolicyFilesCount) in-policy files optimized, saved $($status.SavedSpace) bytes."
            """));
        Step("dedup optimization done");
        Files.FlushWrite($@"{root}d\b.bin", fs => Files.WriteAt(fs, 300000, Seeded.Bytes(10000, 211)));
        Files.FlushWrite($@"{root}d\sub\c.bin", fs => Files.Append(fs, Seeded.Bytes(50000, 212)));
    }

    /// <summary>Runs one ReFS dedup job and waits for it to start and finish (the last run time changes and Running is false), at most 30 minutes.</summary>
    private void ReFsDedupJob(string label)
    {
        var output = RoleCmdlets.Run($$"""
            $before = (Get-ReFSDedupStatus -Volume '{{Letter}}:').LastRunTime
            Start-ReFSDedupJob -Volume '{{Letter}}:' -FullRun -MinimumLastModifiedTimeHours 0 | Out-Null
            $deadline = (Get-Date).AddMinutes(30)
            do {
                Start-Sleep -Seconds 10
                $status = Get-ReFSDedupStatus -Volume '{{Letter}}:'
            } while (($status.Running -or $status.LastRunTime -eq $before -or $status.LastRunTime.Year -lt 2000) -and (Get-Date) -lt $deadline)
            "STEP|running $($status.Running), last run $($status.LastRunTime), savings $($status.TotalSavings), compressed clusters $($status.VolumeTotalCompressedClusters)"
            "NOTE|$((($status | Format-List * | Out-String).Trim() -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ }) -join '; ')"
            """);
        foreach (var line in output.Split('\n').Select(l => l.TrimEnd('\r')))
        {
            if (line.StartsWith("STEP|", StringComparison.Ordinal))
            {
                Step($"ReFS dedup ({label}): {line[5..]}");
            }
            else if (line.StartsWith("NOTE|", StringComparison.Ordinal))
            {
                Notes.Add($"ReFS dedup status ({label}): {line[5..]}");
            }
        }
    }

    private void ReFsDedup(string root, char letter)
    {
        // ReFS's own deduplication and compression (Windows Server 2025, Enable-ReFSDedup): shared clusters through block cloning and
        // compressed containers, no reparse points.
        if (!RoleCmdlets.HasCommand("Enable-ReFSDedup"))
        {
            throw new InvalidOperationException("ReFS deduplication is not available on this Windows.");
        }

        var compress = _compressAfterIdleMinutes > 0 || _compressByClock;
        if (compress)
        {
            // A volume's first file data sits in containers flagged 0x1, which the driver excludes from compression. So 200 MB of unique
            // text is written FIRST to fill those containers, and the dedup files after it land in plain ones. Each 4 KiB block starts
            // with its own number, so no two blocks are alike and the text itself is not deduplicated.
            var pad = string.Concat(Enumerable.Repeat("compressible filler text for the ReFS dedup and compression lab image ", 64))[..4080];
            using (var fs = File.Create($"{root}bulk.txt"))
            {
                for (var i = 0; i < 51200; i++)
                {
                    fs.Write(Encoding.ASCII.GetBytes(string.Format(CultureInfo.InvariantCulture, "{0:D15} ", i) + pad), 0, 4096);
                }
            }

            FlushVolume();
        }

        DedupContent.Write(root, WriteFile, (path, stream, bytes) => WriteNamedStream(path, stream, bytes));
        FlushVolume();
        RoleCmdlets.Run($"Enable-ReFSDedup -Volume '{letter}:' -Type DedupAndCompress | Out-Null");
        ReFsDedupJob("first job");
        if (compress)
        {
            var shifted = false;
            var timeSync = new List<ServiceController>();
            if (_compressByClock)
            {
                // A container counts as idle when the wall clock minus its last heat-generation stamp is >= 30 minutes. Unproven shortcut:
                // the clock is moved an hour forward for the compression run and back afterwards. Hyper-V time sync and w32time are stopped
                // meanwhile so they do not undo it.
                foreach (var name in new[] { "vmictimesync", "W32Time" })
                {
                    try
                    {
                        var service = new ServiceController(name);
                        if (service.Status == ServiceControllerStatus.Running)
                        {
                            service.Stop();
                            service.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(60));
                            timeSync.Add(service);
                        }
                    }
                    catch (InvalidOperationException)
                    {
                    }
                }

                FileNative.AdjustClock(TimeSpan.FromHours(1));
                shifted = true;
                Notes.Add($"Clock moved forward one hour for compression (stopped: {string.Join(", ", timeSync.Select(s => s.ServiceName))}).");
                Step("clock moved forward one hour");
            }
            else
            {
                // Nothing may touch the volume meanwhile: reading or writing makes its containers "hot" again.
                Step($"leaving the volume idle for {_compressAfterIdleMinutes} minutes");
                Thread.Sleep(TimeSpan.FromMinutes(_compressAfterIdleMinutes));
            }

            try
            {
                // The dedup job itself compressed nothing on WIN2025 (driver 10.0.26100.33822), so the containers are compressed with
                // refsutil, as Compress-ReFsFixtures.ps1 did.
                Notes.Add($"refsutil compression /c /f LZ4: {Tool("refsutil", "compression", "/c", "/f", "LZ4", $"{letter}:")}");
                // /c only starts a run: poll until it reports stopped twice in a row (the first may precede the start), at most 30 minutes.
                var deadline = DateTime.Now.AddMinutes(30);
                var idle = 0;
                Sleep(10);
                while (idle < 2 && DateTime.Now < deadline)
                {
                    idle = Tool("refsutil", "compression", "/q", $"{letter}:").Contains("currently stopped", StringComparison.OrdinalIgnoreCase) ? idle + 1 : 0;
                    Sleep(5);
                }

                if (idle < 2)
                {
                    Notes.Add("WARNING: refsutil compression did not report stopped within 30 minutes.");
                }

                var query = Tool("refsutil", "compression", "/q", $"{letter}:");
                var lines = query.Split('\n').Select(l => l.Trim()).Where(l => l.Length > 0).ToList();
                Notes.Add($"refsutil compression /q: {string.Join("; ", lines)}");
                Step($"compression: {string.Join(' ', lines.Where(l => l.Contains("Percentage", StringComparison.OrdinalIgnoreCase)))}");
                if (Regex.IsMatch(query, @"Percentage of volume data compressed:\s+0%", RegexOptions.IgnoreCase))
                {
                    Notes.Add("WARNING: refsutil compressed nothing.");
                }
            }
            finally
            {
                if (shifted)
                {
                    FileNative.AdjustClock(TimeSpan.FromHours(-1));
                    Step("clock moved back");
                }

                foreach (var service in timeSync)
                {
                    try { service.Start(); } catch (InvalidOperationException) { }
                }
            }
        }

        Step("ReFS dedup job done");
        Files.FlushWrite($@"{root}d\b.bin", fs => Files.WriteAt(fs, 300000, Seeded.Bytes(10000, 211)));
    }

    private void DirtySnap(string root)
    {
        // Stream snapshots after the last checkpoint (aimed at a CreateTable under the 3.6-3.10 stream path, kind 0x1C0:
        // UpgradeUnnamedDataStreamToStreamSet gives the unnamed stream one run table per version).
        Directory.CreateDirectory($"{root}s");
        WriteFile($@"{root}s\first.bin", Seeded.Bytes(300000, 131));       // first snapshot after the flush
        WriteFile($@"{root}s\second.bin", Seeded.Bytes(200000, 132));      // already a stream set before the flush
        WriteFile($@"{root}s\empty.bin", []);                               // snapshot of an empty stream
        WriteFile($@"{root}s\tiny.txt", Seeded.Bytes(60, 133));            // snapshot of a resident stream
        WriteFile($@"{root}s\same.bin", Seeded.Bytes(30000, 134));         // untouched control
        Snapshot(@"streamsnapshot s\second.bin old", "old", $@"{root}s\second.bin");
        Files.FlushWrite($@"{root}s\second.bin", fs => Files.WriteAt(fs, 10000, Seeded.Bytes(50000, 135)));
        FlushedState(root);

        // refsutil runs in its own process with no flush of the file, so each snapshot is followed by a flushed write, which also pushes
        // the log to the disk. No wait before the copy: the driver checkpoints within seconds.
        Snapshot(@"streamsnapshot s\first.bin snap1", "snap1", $@"{root}s\first.bin");
        Files.FlushWrite($@"{root}s\first.bin", fs => Files.WriteAt(fs, 50000, Seeded.Bytes(100000, 141)));
        Snapshot(@"streamsnapshot s\second.bin new", "new", $@"{root}s\second.bin");
        Files.FlushWrite($@"{root}s\second.bin", fs => Files.Append(fs, Seeded.Bytes(80000, 142)));
        Snapshot(@"streamsnapshot s\empty.bin snap1", "snap1", $@"{root}s\empty.bin");
        Files.FlushWrite($@"{root}s\empty.bin", fs => fs.Write(Seeded.Bytes(120000, 143)));
        Snapshot(@"streamsnapshot s\tiny.txt snap1", "snap1", $@"{root}s\tiny.txt");
        Files.FlushWrite($@"{root}s\tiny.txt", fs => Files.Append(fs, Seeded.Bytes(90000, 144)));
        Files.FlushWrite($@"{root}s\fresh.bin", fs => fs.Write(Seeded.Bytes(150000, 145)));
        Snapshot(@"streamsnapshot s\fresh.bin snap1", "snap1", $@"{root}s\fresh.bin");
        Files.FlushWrite($@"{root}s\fresh.bin", fs => Files.WriteAt(fs, 0, Seeded.Bytes(40000, 146)));
    }

    private void DirtyFrag(string root)
    {
        // Files with many runs: two files grow in turn, one cluster at a time, each write forced to disk, so their clusters interleave.
        // few-*.bin get about 600 runs each, many-*.bin about 3500 (a run table that no longer fits the file record).
        Directory.CreateDirectory($"{root}f");
        foreach (var (set, count, seed) in new[] { ("few", 600, 61), ("many", 3500, 63) })
        {
            using (var first = new FileStream($@"{root}f\{set}-a.bin", FileMode.Create, FileAccess.Write, FileShare.Read))
            using (var second = new FileStream($@"{root}f\{set}-b.bin", FileMode.Create, FileAccess.Write, FileShare.Read))
            {
                var one = Seeded.Bytes(_clusterSize, seed);
                var two = Seeded.Bytes(_clusterSize, seed + 1);
                for (var i = 0; i < count; i++)
                {
                    one[0] = (byte)(i & 0xFF);
                    one[1] = (byte)(i >> 8);
                    two[0] = one[0];
                    two[1] = one[1];
                    first.Write(one);
                    first.Flush(true);
                    second.Write(two);
                    second.Flush(true);
                }
            }

            // How fragmented the files really are goes into the notes: a contiguous result must be visible in the manifest.
            foreach (var half in new[] { "a", "b" })
            {
                int extents;
                try
                {
                    extents = ToolRunner.Run("fsutil", ["file", "queryextents", $@"{root}f\{set}-{half}.bin"]).Lines.Count(l => l.Contains("VCN", StringComparison.OrdinalIgnoreCase));
                }
                catch (Exception e) when (e is IOException or System.ComponentModel.Win32Exception)
                {
                    extents = -1;
                }

                Notes.Add($"{set}-{half}.bin: {count} clusters written in turn, {extents} extent(s) reported by fsutil");
            }

            Step($"{set}: {count} interleaved clusters per file");
        }

        WriteFile($@"{root}f\same.bin", Seeded.Bytes(30000, 65));        // untouched control
        FlushedState(root);

        // Phase 2: changes to the fragmented files forced to disk, no volume flush.
        foreach (var prefix in new[] { "few", "many" })
        {
            Files.FlushWrite($@"{root}f\{prefix}-a.bin", fs => Files.Append(fs, Seeded.Bytes(180000, 66)));
            Files.FlushWrite($@"{root}f\{prefix}-b.bin", fs => fs.SetLength(fs.Length - 10 * _clusterSize - 123));
        }
    }

    private void DirtyIntegrity(string root)
    {
        // Integrity streams (the volume is formatted with them on): allocations, an overwrite (which moves the data to new clusters) and a
        // new file after the last volume flush.
        Directory.CreateDirectory($"{root}i");
        WriteFile($@"{root}i\append.bin", Seeded.Bytes(120000, 71));
        WriteFile($@"{root}i\overwrite.bin", Seeded.Bytes(400000, 72));
        WriteFile($@"{root}i\grow.bin", Seeded.Bytes(50000, 73));
        WriteFile($@"{root}i\shrink.bin", Seeded.Bytes(400000, 74));
        WriteFile($@"{root}i\same.bin", Seeded.Bytes(30000, 75));        // untouched control
        FlushedState(root);

        Files.FlushWrite($@"{root}i\append.bin", fs => Files.Append(fs, Seeded.Bytes(180000, 76)));
        Files.FlushWrite($@"{root}i\overwrite.bin", fs => Files.WriteAt(fs, 150000, Seeded.Bytes(100000, 77)));
        Files.FlushWrite($@"{root}i\grow.bin", fs => fs.SetLength(900000));
        Files.FlushWrite($@"{root}i\shrink.bin", fs => fs.SetLength(123456));
        Files.FlushWrite($@"{root}i\new.bin", fs => fs.Write(Seeded.Bytes(250000, 78)));
    }

    private void Clone(string root)
    {
        // Block clones after the last volume flush, into a new file and into the middle of an existing one: in i\ with integrity streams
        // (the volume default here), in p\ without. In refs.sys the clone of a checksummed stream is the one path that logs an allocation
        // with placeholder checksums (CmsStream::DuplicateExtents).
        Files.Directories($"{root}i", $"{root}p");
        FileNative.SetIntegrity($"{root}p", false);
        foreach (var folder in new[] { "i", "p" })
        {
            WriteFile($@"{root}{folder}\source.bin", Seeded.Bytes(128 * _clusterSize, 81));
            WriteFile($@"{root}{folder}\into.bin", Seeded.Bytes(128 * _clusterSize, 82));
            WriteFile($@"{root}{folder}\same.bin", Seeded.Bytes(30000, 83));   // untouched control
        }

        FlushedState(root);

        foreach (var folder in new[] { "i", "p" })
        {
            Files.FlushWrite($@"{root}{folder}\new.bin", fs => fs.SetLength(64 * _clusterSize));
            ReFsNative.DuplicateExtents($@"{root}{folder}\source.bin", $@"{root}{folder}\new.bin", 0, 0, 64 * _clusterSize);
            ReFsNative.DuplicateExtents($@"{root}{folder}\source.bin", $@"{root}{folder}\into.bin", 16 * _clusterSize, 32 * _clusterSize, 40 * _clusterSize);
            Notes.Add($@"{folder}: integrity {(FileNative.GetIntegrity($@"{root}{folder}\new.bin") == true ? "True" : "False")} on new.bin");
        }
    }

    private void DirtyOpen(string root)
    {
        // Extending writes on handles that stay open while the image is copied: no FlushFileBuffers and no cleanup, so the driver's lazy
        // size update (stream summary) may be on disk while standard information still has the old size.
        Directory.CreateDirectory($"{root}o");
        foreach (var (file, seed) in new[] { ("cached", 81), ("writethrough", 82), ("flushed", 83), ("setlength", 84), ("same", 85) })
        {
            WriteFile($@"{root}o\{file}.bin", Seeded.Bytes(100000, seed));
        }

        FlushedState(root);

        var open = new List<FileStream>();
        try
        {
            const FileShare share = FileShare.ReadWrite;
            var fs = new FileStream($@"{root}o\cached.bin", FileMode.Open, FileAccess.ReadWrite, share);
            open.Add(fs);
            Files.Append(fs, Seeded.Bytes(300000, 91));
            fs.Flush();                                                                  // cached, no FlushFileBuffers
            fs = new FileStream($@"{root}o\writethrough.bin", FileMode.Open, FileAccess.ReadWrite, share, 4096, FileOptions.WriteThrough);
            open.Add(fs);
            Files.Append(fs, Seeded.Bytes(300000, 92));
            fs.Flush();                                                                  // write-through
            fs = new FileStream($@"{root}o\flushed.bin", FileMode.Open, FileAccess.ReadWrite, share);
            open.Add(fs);
            Files.Append(fs, Seeded.Bytes(300000, 93));
            fs.Flush(true);                                                              // control: FlushFileBuffers
            fs = new FileStream($@"{root}o\setlength.bin", FileMode.Open, FileAccess.ReadWrite, share);
            open.Add(fs);
            fs.SetLength(900000);                                                        // control: SetEndOfFile
            fs = new FileStream($@"{root}o\new.bin", FileMode.CreateNew, FileAccess.ReadWrite, share);
            open.Add(fs);
            fs.Write(Seeded.Bytes(250000, 94));
            fs.Flush();                                                                  // new file, cached
            // Time for the lazy writer to write the data and the new sizes; the handles stay open through the copy.
            Sleep(20);
            var listed = string.Join(", ", new DirectoryInfo($"{root}o").GetFiles().Select(f => $"{f.Name}={f.Length}"));
            Notes.Add($"Listed sizes while the handles were open (before the copy): {listed}.");
            CopyWorkImage("copied with the handles open");
        }
        finally
        {
            foreach (var handle in open)
            {
                handle.Dispose();
            }
        }
    }

    private void DirtyChurn(string root)
    {
        Directory.CreateDirectory($"{root}c");
        for (var i = 0; i < 200; i++)
        {
            var dir = $@"{root}c\d{i:000}";
            Directory.CreateDirectory(dir);
            WriteFile($@"{dir}\a.bin", Seeded.Bytes(1000 + 37 * i, i));
            WriteFile($@"{dir}\b.bin", Seeded.Bytes(20000 + 101 * i, i + 7));
        }

        FlushVolume();
        Sleep(2);

        // The churn runs in its own process (this generator's "churn" command) so that it goes on while this one copies the image. It
        // stops when the stop file exists.
        var stopFile = Path.Combine(WorkDir, Name + ".stop");
        var churnLog = Path.Combine(WorkDir, Name + ".churn.log");
        var info = new ProcessStartInfo(Environment.ProcessPath!) { UseShellExecute = false, CreateNoWindow = true };
        foreach (var argument in new[] { "churn", "--root", root, "--stop", stopFile, "--log", churnLog, "--seed", _churnSeed.ToString(CultureInfo.InvariantCulture), "--threads", _churnThreads.ToString(CultureInfo.InvariantCulture) })
        {
            info.ArgumentList.Add(argument);
        }

        using var process = Process.Start(info)!;
        Step($"churn started (pid {process.Id}), copying after {_churnSeconds} s");
        Sleep(_churnSeconds);
        string LogText() => File.Exists(churnLog) ? File.ReadAllText(churnLog) : "";
        if (process.HasExited)
        {
            throw new InvalidOperationException($"The churn process stopped early: {LogText()}");
        }

        // The copy is taken while the churn goes on: the volume changes under the copy, as it would under a disconnect.
        CopyWorkImage(step: null);
        var stillRunning = !process.HasExited;
        File.WriteAllText(stopFile, "stop");
        if (!process.WaitForExit(120000))
        {
            process.Kill();
        }

        Notes.Add($"Churn: {_churnSeconds} s before the copy, seed {_churnSeed}, {_churnThreads} threads, operations/failures {LogText()}, still running at the end of the copy: {(stillRunning ? "True" : "False")}.");
        foreach (var file in new[] { stopFile, churnLog })
        {
            try { File.Delete(file); } catch (IOException) { }
        }

        Step("churn stopped");
    }
}
