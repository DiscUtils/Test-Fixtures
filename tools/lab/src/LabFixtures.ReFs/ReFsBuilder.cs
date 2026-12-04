using System.Globalization;
using System.Runtime.Versioning;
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

namespace LabFixtures.ReFs;

/// <summary>
/// Builds one ReFS fixture image and a Windows-side manifest of what the volume holds. The scenarios are in ReFsScenarios.cs and
/// ReFsFixtures.cs; see <see cref="Program.Usage"/>.
/// </summary>
[SupportedOSPlatform("windows")]
internal sealed partial class ReFsBuilder : LabBuilder
{
    public static readonly string[] Scenarios =
    [
        "kitchen", "plain", "casesens", "checksum", "dirtyextend", "dirtytables", "dirtysnap", "dedup", "refsdedup", "dirtynames", "dirtyfrag",
        "dirtyintegrity", "dirtyclone", "clone", "dirtyclonemore", "clonemore", "hardlinks", "efs", "rich", "upgrade", "dirtychurn", "dirtyopen",
        "readback", "activity", "dirtyactivity", "fixture", "fixture-ea", "fixture-devdrive", "fixture-dirty", "fixture-dirtydata",
        "fixture-dirtyextent", "fixture-dirtystructure",
    ];

    /// <summary>The clean scenarios the kitchen puts on one volume, each in a folder named after it.</summary>
    public static readonly string[] KitchenParts = ["plain", "casesens", "rich", "hardlinks", "checksum", "clone", "clonemore", "efs"];

    private static readonly string[] IntegrityScenarios = ["checksum", "dirtyintegrity", "dirtyclone", "clone", "dirtyclonemore", "clonemore"];

    private const string DedupTag = "0x80000013";   // IO_REPARSE_TAG_DEDUP

    private readonly string _scenario;
    private readonly int _sizeMB;
    private int _clusterSize;
    private readonly bool _sha256;
    private readonly string _kernelFormat;
    private readonly string _source;
    private readonly int _churnSeconds;
    private readonly int _compressAfterIdleMinutes;
    private readonly bool _compressByClock;
    private readonly int _churnSeed;
    private readonly int _churnThreads;
    private readonly string _compression;
    private readonly int _compressionLevel;
    private readonly int _compressionChunkSize;
    private readonly int _coldWaitMinutes;
    private readonly int _churnOperations;
    private readonly string _folder;
    private JsonArray? _oldState;
    private int _traced;

    public ReFsBuilder(ArgReader args)
        : base(args.Required("Name"), args.String("WorkDir", Program.DefaultWorkDir)!)
    {
        _scenario = args.Choice("Scenario", "", Scenarios);
        // The fixture scenarios' own default sizes (the 1 GiB sparse file of "fixture" is allocated first; a Dev Drive is 50 GB at least).
        _sizeMB = args.Int("SizeMB", _scenario switch { "fixture" => 4096, "fixture-devdrive" => 51200, _ => 2048 }, min: 1);
        _clusterSize = args.Int("ClusterSize", 4096, [4096, 65536]);
        _sha256 = args.Flag("Sha256");
        _kernelFormat = args.Choice("KernelFormat", "", "", "CRC64", "SHA256", "XXH64");
        _source = args.String("Source", "")!;
        _churnSeconds = args.Int("ChurnSeconds", 60);
        _compressAfterIdleMinutes = args.Int("CompressAfterIdleMinutes", 0, min: 0);
        _compressByClock = args.Flag("CompressByClock");
        _churnSeed = args.Int("ChurnSeed", 1);
        _churnThreads = args.Int("ChurnThreads", 8, min: 1);
        _compression = args.Choice("Compression", "None", "None", "LZ4", "ZSTD");
        _compressionLevel = args.Int("CompressionLevel", 0, min: 0, max: 22);
        _compressionChunkSize = args.Int("CompressionChunkSize", 0);
        if (_compressionChunkSize != 0 && ((_compressionChunkSize & (_compressionChunkSize - 1)) != 0 || _compressionChunkSize < 4096 || _compressionChunkSize > 64 << 20))
        {
            throw new UsageException("--compression-chunk-size must be 0 or a power of two from 4096 to 64 MiB.");
        }

        _coldWaitMinutes = args.Int("ColdWaitMinutes", 35, min: 0, max: 600);
        _churnOperations = args.Int("ChurnOperations", 0, min: 0, max: 1000000);
        _folder = args.String("Folder", "")!;
        args.ThrowOnUnknown();
    }

    /// <summary>The fixture-dirty* scenarios (ports of the tools\fixtures dirty builders) are dirty too: fixed image, copy while mounted, "before".</summary>
    private bool Dirty => _scenario.StartsWith("dirty", StringComparison.Ordinal) || _scenario.StartsWith("fixture-dirty", StringComparison.Ordinal);

    private bool Activity => _scenario is "activity" or "dirtyactivity";

    /// <summary>A fixed .vhd is copied as a raw disk; dirtyactivity's 2 TB volume cannot be fixed, so its expandable .vhdx is copied while mounted.</summary>
    private bool FixedImage => Dirty && _scenario != "dirtyactivity";

    private bool Readback => _scenario == "readback";

    private bool Upgrade => _scenario == "upgrade";

    // ---- writers ----

    private static void WriteFile(string path, byte[] bytes) => Files.WriteAllBytes(path, bytes);

    /// <summary>A line as PowerShell 7's Set-Content wrote it without -NoNewline (the texts are ASCII, so UTF-8 and ASCII agree).</summary>
    private static byte[] Line(string text) => Encoding.ASCII.GetBytes(text + "\r\n");

    /// <summary>
    /// Writes a named stream through a temporary file and cmd's "type &gt; file:stream" (no FlushFileBuffers: the dirty scenarios rely on
    /// it). Older ReFS versions limit or refuse streams: the smaller fallback is tried next, and a stream that cannot be written at all
    /// is recorded in the notes.
    /// </summary>
    private void WriteNamedStream(string path, string stream, byte[] bytes, byte[]? fallback = null)
    {
        var temp = Path.Combine(WorkDir, Name + ".stream.tmp");
        foreach (var candidate in new[] { bytes, fallback })
        {
            if (candidate is null)
            {
                continue;
            }

            Files.WriteAllBytes(temp, candidate);
            var result = ToolRunner.Cmd($"type \"{temp}\" > \"{path}:{stream}\"");
            var written = ReFsNative.PowerShellStreams(path).Where(s => s.Name.Equals(stream, StringComparison.OrdinalIgnoreCase)).ToList();
            File.Delete(temp);
            if (result.ExitCode == 0 && written.Count == 1 && written[0].Size == candidate.Length)
            {
                return;
            }

            Notes.Add($"Stream {stream} ({candidate.Length} bytes) on {Path.GetFileName(path)} failed: {result.Output.Trim()}");
            try { File.Delete($"{path}:{stream}"); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
        }
    }

    private static byte[] ReadBack(string path, string? stream) => File.ReadAllBytes(stream is null ? path : $"{path}:{stream}");

    private string OptionalTool(string what, string exe, params string[] arguments)
    {
        var output = "";
        Optional(what, () => output = Tool(exe, arguments));
        return output;
    }

    /// <summary>refsutil streamsnapshot /c, its output in the notes; optional.</summary>
    private void Snapshot(string what, string name, string file) =>
        Optional(what, () => Notes.Add(Tool("refsutil", "streamsnapshot", "/c", name, file)));

    private static void CheckCmd(string command)
    {
        var result = ToolRunner.Cmd(command);
        if (result.ExitCode != 0)
        {
            throw new IOException($"cmd /c {command} failed ({result.ExitCode}): {result.Output.Trim()}");
        }
    }

    private static int _refsutilExit;

    /// <summary>refsutil's output as lines; never throws (a Windows without the verb only leaves its message in the log).</summary>
    private static List<string> RefsUtilOutput(params string[] arguments)
    {
        try
        {
            var result = ToolRunner.Run("refsutil", arguments);
            _refsutilExit = result.ExitCode;
            return result.Lines.ToList();
        }
        catch (Exception e) when (e is IOException or System.ComponentModel.Win32Exception)
        {
            _refsutilExit = -1;
            return [$"refsutil failed: {e.Message.Trim()}"];
        }
    }

    private static string RefsInfo(char letter) => ToolRunner.Run("fsutil", ["fsinfo", "refsinfo", $"{letter}:"]).Output.Trim();

    [GeneratedRegex(@"0x[0-9a-fA-F]+")]
    private static partial Regex HexNumber();

    [GeneratedRegex(@"\s+")]
    private static partial Regex WhiteSpace();

    // ---- read-back ----

    private JsonObject Entry(FileSystemInfo item, string root)
    {
        var relative = item.FullName[root.Length..];
        var full = item.FullName;
        var directory = item is DirectoryInfo;
        var entry = new JsonObject { ["path"] = relative, ["directory"] = directory, ["attributes"] = (int)item.Attributes };
        if (_traced < 12)
        {
            _traced++;
            Step($"reading back {relative}");
        }

        var id = HexNumber().Match(ToolRunner.Run("fsutil", ["file", "queryFileID", full]).Output.Trim());
        if (id.Success)
        {
            entry["fileId"] = id.Value;
        }

        var isReparse = (item.Attributes & FileAttributes.ReparsePoint) != 0;
        // Read before the content is read back (that can change the access time, which is therefore not recorded).
        var basic = FileNative.BasicInfo(full);
        entry["created"] = basic[0];
        entry["modified"] = basic[2];
        entry["changed"] = basic[3];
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

        var dedupFile = false;
        if (isReparse)
        {
            var point = FileNative.QueryReparse(full);
            var reparse = new JsonObject { ["tag"] = point.TagText, ["dataLength"] = point.DataLength };
            if (point.IsLink)
            {
                reparse["substituteName"] = point.SubstituteName;
                reparse["printName"] = point.PrintName;
                reparse["flags"] = point.Flags;
            }

            // A Data Deduplication point is not a link: Windows reads the file's content through the dedup filter.
            dedupFile = point.TagText == DedupTag;
            if (dedupFile)
            {
                reparse["data"] = FileNative.ReparseBytes(full);
            }

            entry["reparse"] = reparse;
        }

        if (directory)
        {
            var text = ToolRunner.Run("fsutil", ["file", "queryCaseSensitiveInfo", full]).Output.Trim();
            entry["caseSensitive"] = text.Contains("is enabled", StringComparison.OrdinalIgnoreCase) ? true
                : text.Contains("is disabled", StringComparison.OrdinalIgnoreCase) ? false : null;
            return entry;
        }

        // A reparse point's content is not read: Windows would follow a link to its target.
        if (isReparse && !dedupFile)
        {
            return entry;
        }

        var file = (FileInfo)item;
        if (file.Length > 256L << 20)
        {
            // Hashed as a stream: read whole, a large file (fixture's 1 GiB sparse.bin) would need as much memory again.
            entry["length"] = new FileInfo(full).Length;
            entry["sha256"] = Seeded.FileSha(full);
        }
        else
        {
            var data = ReadBack(full, null);
            entry["length"] = data.Length;
            entry["sha256"] = Seeded.Sha(data);
        }

        var streams = new JsonArray();
        foreach (var (name, _) in ReFsNative.PowerShellStreams(full).Where(s => s.Name != ":$DATA"))
        {
            // A stream snapshot is listed as "<name>:$SNAPSHOT" and is opened by its name alone.
            var snapshot = name.EndsWith(":$SNAPSHOT", StringComparison.Ordinal);
            var streamName = snapshot ? name[..^":$SNAPSHOT".Length] : name;
            var bytes = ReadBack(full, streamName);
            streams.Add(new JsonObject { ["name"] = streamName, ["snapshot"] = snapshot, ["length"] = bytes.Length, ["sha256"] = Seeded.Sha(bytes) });
        }

        entry["streams"] = streams;
        var links = ToolRunner.Run("fsutil", ["hardlink", "list", full]).Lines.Select(l => l.Trim()).Where(l => l.Length > 0).ToList();
        if (links.Count > 1)
        {
            entry["hardLinks"] = Strings(links);
        }

        if (FileNative.GetIntegrity(full) is { } integrity)
        {
            entry["integrity"] = integrity;
        }

        // The size the directory listing gives, taken again now that the file has been read back through this name.
        entry["listedLength"] = ManifestWalk.ListedLength(file);
        return entry;
    }

    private JsonArray Manifest(string root) => ManifestWalk.Walk(root, skipSystemVolumeInformationEverywhere: true, Entry);

    /// <summary>The flush, sleep, read, flush, sleep that ends the first phase of a cut-off scenario.</summary>
    private void FlushedState(string root)
    {
        FlushVolume();
        Sleep(2);
        _oldState = Manifest(root);
        FlushVolume();
        Sleep(2);
    }

    // ---- the build ----

    private void Format(char letter)
    {
        var label = Name[..Math.Min(32, Name.Length)];
        var integrity = IntegrityScenarios.Contains(_scenario);
        if (_kernelFormat.Length > 0)
        {
            // "refsutil kernelformat /mdc <type>" (ReFS 3.14 builds that have it): the only way found to choose CRC64 or XXH64 metadata
            // checksums. Integrity scenarios add /i (data checksums of the same type).
            List<string> arguments = ["kernelformat", $@"\??\{letter}:", "/cs", _clusterSize.ToString(CultureInfo.InvariantCulture), "/mdc", _kernelFormat, "/l", label];
            if (integrity)
            {
                arguments.Add("/i");
            }

            Notes.Add($"refsutil {string.Join(' ', arguments)}: {Tool("refsutil", [.. arguments])}");
            Sleep(2);
            if (FileNative.FileSystemName(letter) != "ReFS")
            {
                throw new IOException($"refsutil kernelformat did not leave a ReFS volume on {letter}:");
            }
        }
        else if (_scenario == "fixture-devdrive")
        {
            // A Dev Drive: Format-Volume -DevDrive, or format /DevDrv where that parameter is missing. The cluster size is the one the
            // Dev Drive format picks.
            if (StorageCim.FormatHas("DevDrive"))
            {
                StorageCim.Format(letter, "ReFS", label, null, new Dictionary<string, object?> { ["DevDrive"] = true });
            }
            else
            {
                var result = ToolRunner.Run("format.com", [$"{letter}:", "/FS:ReFS", "/DevDrv", "/Q", $"/V:{label}"], input: "Y\r\n");
                if (result.ExitCode != 0)
                {
                    throw new IOException($"format /DevDrv failed ({result.ExitCode}): {result.Output.Trim()}");
                }

                Notes.Add("Formatted with format /DevDrv (Format-Volume has no -DevDrive here).");
            }

            _clusterSize = FileNative.ClusterSize(letter);
        }
        else
        {
            var extra = new Dictionary<string, object?>();
            if (integrity)
            {
                extra["SetIntegrityStreams"] = true;
            }

            if (_sha256)
            {
                extra["SHA256Checksums"] = true;
            }

            try
            {
                StorageCim.Format(letter, "ReFS", label, _clusterSize, extra);
            }
            catch (Exception e) when (_clusterSize != 65536 && e is IOException or System.Management.ManagementException)
            {
                // ReFS 1.x (Server 2012 and 2012 R2) only has 64 KiB clusters.
                Notes.Add($"Format with {_clusterSize}-byte clusters failed ({e.Message.Trim()}); used 65536.");
                _clusterSize = 65536;
                StorageCim.Format(letter, "ReFS", label, _clusterSize, extra);
            }
        }
    }

    public string Build()
    {
        Step($"start {_scenario} on {Environment.MachineName}");
        var extension = FixedImage || Readback ? ".vhd" : ".vhdx";
        Image = Path.Combine(WorkDir, Name + extension);
        Work = Dirty ? Path.Combine(WorkDir, Name + ".work" + extension) : Image;
        var manifestPath = Path.Combine(WorkDir, Name + ".manifest.json");
        if (Upgrade && !File.Exists(Image))
        {
            throw new FileNotFoundException($"{Image} (the image to upgrade) is missing.");
        }

        if (Readback && !File.Exists(Path.Combine(WorkDir, _source)))
        {
            throw new FileNotFoundException($"{Path.Combine(WorkDir, _source)} (the gzipped copy to read back) is missing.");
        }

        foreach (var existing in new[] { Image, Work, manifestPath })
        {
            if (File.Exists(existing) && !(Upgrade && existing != manifestPath))
            {
                throw new IOException($"{existing} already exists; refusing to overwrite.");
            }
        }

        var driver = DriverVersion("refs.sys");
        var osName = OsName();
        string? refsInfoAtMount = null;
        string refsInfo;
        JsonArray entries;

        FolderMode = _folder.Length > 0;
        string? folderRoot = null;
        if (FolderMode)
        {
            if (Readback || Upgrade || Activity || _scenario == "fixture-devdrive")
            {
                throw new UsageException($"--folder does not take {_scenario}.");
            }

            folderRoot = Path.GetFullPath(_folder).TrimEnd('\\') + "\\";
            if (Directory.EnumerateFileSystemEntries(folderRoot).Any())
            {
                throw new IOException($"{folderRoot} is not empty.");
            }

            Notes.Add($"Folder mode: written into {folderRoot} without an image.");
        }
        else if (Readback)
        {
            VhdFooter.ExpandRawToVhd(Path.Combine(WorkDir, _source), Image);
            Step($"expanded {_source} to {Image}");
        }
        else if (!Upgrade)
        {
            CreateImage(Work, _sizeMB, FixedImage);
        }

        VirtualDisk? disk = null;
        try
        {
            char letter;
            if (folderRoot is not null)
            {
                // No volume: the content goes into the folder, the flushes and the cut-off copy are skipped.
                letter = folderRoot[0];
            }
            else if (Upgrade || Readback)
            {
                // An image built on another VM: Windows upgrades the volume when it mounts it writable. A read-back copy is mounted the
                // same way; the driver replays its log at the mount.
                disk = VirtualDisk.Attach(Work);
                letter = StorageCim.MountExisting(disk.DiskNumber);
                _clusterSize = FileNative.ClusterSize(letter);
                refsInfoAtMount = RefsInfo(letter);
                Letter = letter;
                Step($"mounted {letter}: (source {_source})");
            }
            else
            {
                disk = VirtualDisk.Attach(Work);
                StorageCim.InitializeGpt(disk.DiskNumber);
                // Any free letter: the absolute link testdata\links\sym.txt of the fixture points to whichever it got, and the tests accept
                // any. So several builds can run on one VM at once.
                letter = StorageCim.CreatePartitionWithLetter(disk.DiskNumber);
                Letter = letter;
                Format(letter);
                Step($"formatted {letter}: ({_clusterSize}-byte clusters)");
            }

            var volumeRoot = folderRoot ?? $@"{letter}:\";
            foreach (var part in _scenario == "kitchen" ? KitchenParts : [_scenario])
            {
                var root = volumeRoot;
                if (_scenario == "kitchen")
                {
                    root = $@"{volumeRoot}{part}\";
                    Directory.CreateDirectory(root);
                    if (part is "checksum" or "clone" or "clonemore")
                    {
                        Optional($@"integrity on {part}\", () => FileNative.SetIntegrity(root, true));
                    }

                    // Case-sensitive directories need ReFS 3.10 or later (Server 2016 has no setCaseSensitiveInfo; 2019 refuses it on ReFS):
                    // the part is left out there instead of ending the build.
                    if (part == "casesens")
                    {
                        if (!Optional("kitchen part casesens (setCaseSensitiveInfo)", () => Tool("fsutil", "file", "setCaseSensitiveInfo", root, "enable")))
                        {
                            Directory.Delete(root);
                            Step("kitchen part casesens skipped: setCaseSensitiveInfo is not available");
                            continue;
                        }

                        // The probe's flag is switched off again: new directories inherit it, and the part's "ci" must stay case-insensitive.
                        Tool("fsutil", "file", "setCaseSensitiveInfo", root, "disable");
                    }

                    Step($"kitchen part {part} in {root}");
                }

                WritePart(part, root, letter);
            }

            Step("content written");
            if (!Dirty && !Readback)
            {
                FlushVolume();
            }

            Step("volume flushed");
            if (Activity)
            {
                entries = [];
                var options = new EnumerationOptions { RecurseSubdirectories = true, IgnoreInaccessible = true, AttributesToSkip = 0 };
                Notes.Add($"Entries not listed; Windows counts {Directory.EnumerateFiles(volumeRoot, "*", options).Count()} files and {Directory.EnumerateDirectories(volumeRoot, "*", options).Count()} directories.");
            }
            else
            {
                entries = Manifest(volumeRoot);
            }

            Step($"manifest read back: {entries.Count} entries");
            refsInfo = RefsInfo(letter);
            if (Dirty && !Copied)
            {
                // A crash-consistent copy: the image is copied while the volume is mounted and its log is not checkpointed.
                CopyWorkImage(step: null);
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

        if (Dirty && !Copied)
        {
            throw new IOException("The image could not be copied while mounted.");
        }

        var manifest = new JsonObject
        {
            ["name"] = Name,
            ["scenario"] = _scenario,
            ["image"] = FolderMode ? null : Path.GetFileName(Image),
            ["imageSha256"] = FolderMode ? null : Seeded.FileSha(Image),
            ["imageLength"] = FolderMode ? null : new FileInfo(Image).Length,
            ["builtOn"] = Environment.MachineName,
            ["os"] = osName,
            ["refsDriver"] = driver,
            ["clusterSize"] = _clusterSize,
            ["sha256"] = _sha256,
            ["kernelFormat"] = _kernelFormat,
            ["refsInfo"] = refsInfo,
            ["notes"] = Strings(Notes),
            ["entries"] = entries,
        };
        if (Dirty)
        {
            manifest["before"] = _oldState;
            manifest["note"] = "entries = the state Windows saw at the copy (not flushed); before = the last flushed state.";
        }

        if (Readback)
        {
            manifest["source"] = _source;
            manifest["refsInfoAtMount"] = refsInfoAtMount;
            manifest["note"] = "entries = the content Windows reads after mounting the cut-off copy writable (its own log replay); nothing was written to the volume.";
        }

        if (Upgrade)
        {
            manifest["before"] = _oldState;
            manifest["source"] = _source;
            manifest["refsInfoAtMount"] = refsInfoAtMount;
            manifest["note"] = "before = the content as this Windows read it after mounting the source image; entries = after it added its own files.";
        }

        WriteJson(manifestPath, manifest);
        var shown = FolderMode ? _folder : Image;
        Step($"DONE {shown} {manifestPath}");
        return $"DONE {shown} {manifestPath}";
    }
}
