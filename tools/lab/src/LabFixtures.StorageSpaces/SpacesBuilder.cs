using System.Globalization;
using System.Management;
using System.Runtime.Versioning;
using System.Text.Json.Nodes;
using LabFixtures.Builder;
using LabFixtures.Cli;
using LabFixtures.Content;
using LabFixtures.Storage;
using static LabFixtures.Storage.SpacesCim;

namespace LabFixtures.StorageSpaces;

/// <summary>
/// Builds one Storage Spaces fixture: member .vhdx files attached by this process only, a pool on exactly those disks, virtual disks
/// filled with <see cref="PositionCoded"/> content through their raw devices, a manifest of what Windows reports, then a clean shutdown
/// (virtual disks detached, pool read-only, members released). See <see cref="Program.Usage"/>.
/// </summary>
[SupportedOSPlatform("windows")]
internal sealed class SpacesBuilder : LabBuilder
{
    public static readonly string[] Scenarios = ["simple", "mirror2", "parity", "mirror3", "parity2", "multislab", "interleave", "thin", "sector4k", "degraded", "tiered", "dirtycache", "ntfs", "refs"];

    private const ushort BusTypeSpaces = 0x10;   // STORAGE_BUS_TYPE BusTypeSpaces, MSFT_Disk.BusType

    private const int ChunkSize = 1 << 20;

    private const ulong MiB = 1UL << 20;

    private const ulong GiB = 1UL << 30;

    /// <summary>
    /// One space of a scenario: a plain one (<see cref="Spec"/>) or a tiered one (<see cref="Tiers"/>), and what of it is written: position-coded
    /// content (all of it, or <see cref="Ranges"/>), or, with <see cref="FileSystem"/>, a GPT disk with one partition of that file system
    /// holding <see cref="VolumeFiles"/>.
    /// </summary>
    private sealed record SpacePlan(SpaceSpec Spec, IReadOnlyList<TierPlan>? Tiers = null, IReadOnlyList<(ulong Offset, ulong Length)>? Ranges = null, string? FileSystem = null);

    /// <summary>One tier of a tiered space: New-StorageTier's parameters plus the tier's size in the space.</summary>
    private sealed record TierPlan(string FriendlyName, MediaType MediaType, string Resiliency, ulong Size, ushort Columns = 0, ushort DataCopies = 0, ushort Redundancy = 0);

    private readonly string _scenario;
    private readonly int _members;
    private readonly int _memberSizeMB;
    private readonly uint _memberLogicalSector;
    private readonly ulong _interleave;
    private readonly ulong _logicalSector;
    private readonly uint _seed;
    private readonly bool _dirty;

    /// <summary>What the cut-off scenario writes after the clean fill, just before the shadow copy (in every space).</summary>
    private static readonly (ulong Offset, ulong Length)[] DirtyRanges = [(0, 128 * MiB), (512 * MiB, 64 * MiB)];

    public SpacesBuilder(ArgReader args)
        : base(args.Required("Name"), args.String("WorkDir", Program.DefaultWorkDir)!)
    {
        _scenario = args.Choice("Scenario", "", Scenarios);
        var (members, memberSizeMB, memberLogicalSector) = _scenario switch
        {
            "mirror3" => (5, 8192, 0),
            "parity2" => (7, 8192, 0),
            "interleave" => (4, 16384, 0),
            "sector4k" => (4, 8192, 4096),
            "dirtycache" => (4, 7168, 0),   // 5 GB members leave no room for the mirror's cache after the parity space
            _ => (4, 8192, 0),
        };
        _dirty = _scenario == "dirtycache";
        _members = args.Int("Members", members, min: 1, max: 16);
        _memberSizeMB = args.Int("MemberSizeMB", memberSizeMB, min: 1024);
        _memberLogicalSector = (uint)args.Int("MemberLogicalSector", memberLogicalSector, [0, 512, 4096]);
        _interleave = (ulong)args.Int("Interleave", 262144, min: 4096);
        _logicalSector = (ulong)args.Int("LogicalSector", 0, [0, 512, 4096]);
        _seed = (uint)args.Int("Seed", 1, min: 0);
        args.ThrowOnUnknown();
    }

    /// <summary>The scenario's spaces; space index i (from 1) is the content's space field.</summary>
    private List<SpacePlan> Spaces()
    {
        SpacePlan Plain(int i, ulong size, string resiliency, ushort columns = 0, ushort copies = 0, ushort redundancy = 0, ulong? interleave = null, bool thin = false,
            IReadOnlyList<(ulong, ulong)>? ranges = null) =>
            new(new SpaceSpec($"{Name}-s{i}", size, resiliency, columns, copies, redundancy, interleave ?? _interleave, thin), Ranges: ranges);

        return _scenario switch
        {
            "simple" => [Plain(1, 512 * MiB, "Simple", columns: 1), Plain(2, 1536 * MiB, "Simple", columns: 3)],
            "mirror2" => [Plain(1, 1024 * MiB, "Mirror", columns: 2, copies: 2)],
            "parity" => [Plain(1, 1024 * MiB, "Parity", columns: 3, redundancy: 1)],
            "mirror3" => [Plain(1, 1024 * MiB, "Mirror", columns: 1, copies: 3)],
            "parity2" =>
            [
                Plain(1, 1024 * MiB, "Parity", columns: (ushort)_members, redundancy: 2),
                Plain(2, 1024 * MiB, "Parity", columns: (ushort)_members, redundancy: 2, interleave: 64 * 1024),
            ],

            // Several slabs per column: 6 GiB over 2 columns is 3 GiB per column (1 GiB slabs on 26100), plus a mirror of 2 slabs per column.
            "multislab" => [Plain(1, 6 * GiB, "Simple", columns: 2), Plain(2, 4 * GiB, "Mirror", columns: 2, copies: 2)],

            // The smallest, 64 KiB and the largest interleave each resiliency accepts (parity: 64 KiB to 4 MiB on 26100).
            "interleave" =>
            [
                Plain(1, 1024 * MiB, "Simple", columns: 2, interleave: 16 * 1024),
                Plain(2, 1024 * MiB, "Simple", columns: 2, interleave: 64 * 1024),
                Plain(3, 1024 * MiB, "Simple", columns: 2, interleave: 16 * MiB),
                Plain(4, 1024 * MiB, "Mirror", columns: 2, copies: 2, interleave: 16 * 1024),
                Plain(5, 1024 * MiB, "Mirror", columns: 2, copies: 2, interleave: 64 * 1024),
                Plain(6, 1024 * MiB, "Mirror", columns: 2, copies: 2, interleave: 16 * MiB),
                Plain(7, 1024 * MiB, "Parity", columns: 3, redundancy: 1, interleave: 64 * 1024),
                Plain(8, 1024 * MiB, "Parity", columns: 3, redundancy: 1, interleave: 4 * MiB),
            ],

            // Thin spaces, written only at the start and near the end: most of their slabs stay unallocated.
            "thin" =>
            [
                Plain(1, 4 * GiB, "Simple", columns: 2, thin: true, ranges: [(0, 256 * MiB), (3 * GiB, 64 * MiB)]),
                Plain(2, 4 * GiB, "Mirror", columns: 2, copies: 2, thin: true, ranges: [(0, 256 * MiB), (3 * GiB, 64 * MiB)]),
            ],
            "sector4k" =>
            [
                Plain(1, 1024 * MiB, "Simple", columns: 2),
                Plain(2, 1024 * MiB, "Mirror", columns: 2, copies: 2),
                Plain(3, 1024 * MiB, "Parity", columns: 3, redundancy: 1),
            ],
            "degraded" => [Plain(1, 1024 * MiB, "Mirror", columns: 2, copies: 2), Plain(2, 1024 * MiB, "Parity", columns: 3, redundancy: 1)],

            // Members 0 and 1 are marked SSD, the others HDD; a two-way mirror tier on each.
            "tiered" =>
            [
                new(new SpaceSpec($"{Name}-s1", 0, "Tiered"), Tiers:
                [
                    new($"{Name}-ssd", MediaType.SSD, "Mirror", 1 * GiB, Columns: 1, DataCopies: 2),
                    new($"{Name}-hdd", MediaType.HDD, "Mirror", 2 * GiB, Columns: 1, DataCopies: 2),
                ]),
            ],

            // Parity gets a write-back cache by default (1 GiB on 26100). An explicit 256 MiB cache on a mirror next to it (1 or 2 columns)
            // was refused on 4 members ("not sufficient eligible resources"), so the mirror has none.
            "dirtycache" =>
            [
                Plain(1, 1024 * MiB, "Parity", columns: 3, redundancy: 1),
                Plain(2, 1024 * MiB, "Mirror", columns: 2, copies: 2),
            ],

            // Volumes on spaces: s1 position-coded as everywhere else; s2 a two-way mirror and s3 a single parity, each holding a GPT disk
            // with one NTFS or ReFS partition and a few files (one large enough to cross slabs).
            "ntfs" or "refs" =>
            [
                Plain(1, 1024 * MiB, "Simple", columns: 2),
                Plain(2, 3 * GiB, "Mirror", columns: 2, copies: 2) with { FileSystem = _scenario == "ntfs" ? "NTFS" : "ReFS" },
                Plain(3, 2 * GiB, "Parity", columns: 3, redundancy: 1) with { FileSystem = _scenario == "ntfs" ? "NTFS" : "ReFS" },
            ],
            _ => throw new UsageException($"Unknown scenario {_scenario}."),
        };
    }

    /// <summary>A delivered member: the .vhdx itself, or in the cut-off scenario the raw copy taken from the shadow.</summary>
    private string Member(int index) => Path.Combine(WorkDir, _dirty ? $"{Name}.d{index}.raw" : $"{Name}.d{index}.vhdx");

    /// <summary>The member the pool runs on: <see cref="Member"/>, or in the cut-off scenario a fixed .vhd (raw data plus a 512-byte footer).</summary>
    private string WorkMember(int index) => _dirty ? Path.Combine(WorkDir, $"{Name}.w{index}.vhd") : Member(index);

    private static string Text(object? value) => Convert.ToString(value, CultureInfo.InvariantCulture) ?? "";

    public string Build()
    {
        Step($"start {_scenario} on {Environment.MachineName}");
        if (TryPool(Name) is not null)
        {
            throw new IOException($"A pool named {Name} exists already; run cleanup (or remove it) first.");
        }

        var attached = new List<VirtualDisk?>();
        var spaces = new JsonArray();
        var memberOf = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);   // MSFT_PhysicalDisk.UniqueId -> member index
        var removed = -1;
        var seed = _seed;
        JsonObject poolJson;
        JsonArray physicalJson;
        JsonArray? physicalBeforeJson = null;
        JsonArray? tiersJson = null;
        JsonArray? writesAfter = null;
        try
        {
            for (var i = 0; i < _members; i++)
            {
                VirtualDisk.Create(WorkMember(i), _memberSizeMB, fixedSize: _dirty, logicalSectorSize: _memberLogicalSector);
                attached.Add(VirtualDisk.Attach(WorkMember(i)));
                Step($"member {i}: disk {attached[i]!.DiskNumber}");
            }

            // Only the disks this process attached: their numbers come from the attach itself.
            var physical = attached.Select(a => PoolablePhysicalDisk(a!.DiskNumber)).ToList();
            var pool = CreatePool(Name, physical, _logicalSector);
            Step($"pool {Name}: version {TryProperty(Refresh(pool), "Version") ?? "(none)"}, logical sector {TryProperty(pool, "LogicalSectorSize")}");
            var ours = attached.Select(a => a!.DiskNumber.ToString(CultureInfo.InvariantCulture)).ToList();
            foreach (var disk in PhysicalDisksOf(pool))
            {
                var member = ours.IndexOf(Text(disk["DeviceId"]));
                if (member < 0)
                {
                    throw new IOException($"The pool {Name} holds a disk this build did not attach.");
                }

                memberOf[Text(disk["UniqueId"])] = member;
            }

            var plans = Spaces();
            if (plans.Any(p => p.Tiers is not null))
            {
                // Media types first: a tier takes the disks of its media type.
                foreach (var disk in PhysicalDisksOf(pool))
                {
                    SetMediaType(disk, memberOf[Text(disk["UniqueId"])] < 2 ? MediaType.SSD : MediaType.HDD);
                }

                Step("members 0-1 SSD, the others HDD");
            }

            var index = 0u;
            foreach (var plan in plans)
            {
                index++;
                ManagementObject space;
                if (plan.Tiers is { } tierPlans)
                {
                    var tiers = tierPlans.Select(t => CreateStorageTier(pool, t.FriendlyName, t.MediaType, t.Resiliency, t.Columns, t.DataCopies, t.Redundancy, _interleave)).ToList();
                    space = CreateTieredVirtualDisk(pool, plan.Spec.FriendlyName, tiers, [.. tierPlans.Select(t => t.Size)]);
                }
                else
                {
                    space = CreateVirtualDisk(pool, plan.Spec);
                }

                if (plan.FileSystem is { } fileSystem)
                {
                    var volume = FormatWithFiles(space, index, fileSystem);
                    var json = SpaceJson(space, index, seed, null, false);
                    json["fileSystem"] = volume;
                    spaces.Add(json);
                    continue;
                }

                var ranges = Fill(space, index, seed, plan.Ranges);
                spaces.Add(SpaceJson(space, index, seed, ranges, plan.Ranges is not null));
            }

            if (_scenario == "degraded")
            {
                (removed, seed, physicalBeforeJson) = Degrade(pool, attached, memberOf, spaces, plans);
            }

            if (_dirty)
            {
                writesAfter = CutOff(pool, spaces, seed + 1);
            }

            // The ground truth, read before shutdown (a detached space has no extents to report).
            poolJson = ToJson(Refresh(pool));
            physicalJson = PhysicalJson(pool, memberOf);
            if (plans.Any(p => p.Tiers is not null))
            {
                tiersJson = new JsonArray([.. TiersOf(pool).Select(t => (JsonNode)ToJson(t))]);
            }

            // Clean shutdown: spaces detached, pool configuration committed read-only, then the members released.
            foreach (var space in VirtualDisksOf(pool))
            {
                if (Detach(space) is var result and not 0)
                {
                    Notes.Add($"Detach of {space["FriendlyName"]} returned {result}; the members were released with the space attached.");
                }
            }

            if (Optional("Set-StoragePool -IsReadOnly", () => SetReadOnly(pool)))
            {
                Step("spaces detached, pool read-only");
            }
        }
        finally
        {
            foreach (var disk in attached)
            {
                disk?.Dispose();
            }
        }

        Step("members released");
        if (_dirty)
        {
            for (var i = 0; i < _members; i++)
            {
                File.Delete(WorkMember(i));
            }
        }

        var images = new JsonArray();
        for (var i = 0; i < _members; i++)
        {
            var image = new JsonObject
            {
                ["file"] = Path.GetFileName(Member(i)),
                ["sha256"] = Seeded.FileSha(Member(i)),
                ["length"] = new FileInfo(Member(i)).Length,
                ["physicalDiskUniqueId"] = memberOf.FirstOrDefault(m => m.Value == i).Key,
            };
            if (_memberLogicalSector != 0)
            {
                image["logicalSectorSize"] = _memberLogicalSector;
            }

            if (i == removed)
            {
                image["removed"] = true;
            }

            images.Add(image);
        }

        Image = Member(0);
        var manifestPath = Path.Combine(WorkDir, Name + ".manifest.json");
        var content = new JsonObject
        {
            ["format"] = "PositionCoded",
            ["version"] = PositionCoded.FormatVersion,
            ["unitSize"] = PositionCoded.UnitSize,
            ["seed"] = seed,
            ["note"] = "Every space is filled from offset 0 to its Size (or only its \"contentRanges\", the rest never written); the unit's space field is the virtual disk's \"spaceIndex\".",
        };
        if (spaces.Any(s => s!["fileSystem"] is not null))
        {
            content["note"] = "Every space without \"fileSystem\" is filled from offset 0 to its Size; the unit's space field is the virtual disk's \"spaceIndex\". " +
                "A space with \"fileSystem\" holds no position-coded content: it is a GPT disk with one partition of that file system, holding the files in \"fileSystem.entries\".";
        }
        if (seed != _seed)
        {
            content["initialSeed"] = _seed;
            content["note"] = $"Every space was filled with seed {_seed}; then member {removed} was removed from the live pool and every space was written again, " +
                $"completely, with seed {seed}. The removed member's columns hold seed {_seed} (stale). The unit's space field is the virtual disk's \"spaceIndex\".";
        }

        var manifest = new JsonObject
        {
            ["name"] = Name,
            ["scenario"] = _scenario,
            ["image"] = Path.GetFileName(Image),
            ["imageSha256"] = images[0]!["sha256"]!.GetValue<string>(),
            ["imageLength"] = images[0]!["length"]!.GetValue<long>(),
            ["images"] = images,
            ["builtOn"] = Environment.MachineName,
            ["os"] = OsName(),
            ["spaceportDriver"] = DriverVersion("spaceport.sys"),
            ["clean"] = true,
            ["shutdown"] = removed < 0
                ? "pool, physicalDisks and virtualDisks were read before shutdown; then every space was set IsManualAttach and detached, the pool set read-only, and the members released."
                : $"member {removed} was detached from the live pool (RetireMissingPhysicalDisks Never) and the spaces written again; pool, physicalDisks and virtualDisks were read " +
                  "after that, then every space was set IsManualAttach and detached, the pool set read-only, and the remaining members released.",
            ["memberSizeMB"] = _memberSizeMB,
            ["content"] = content,
            ["pool"] = poolJson,
            ["physicalDisks"] = physicalJson,
            ["virtualDisks"] = spaces,
            ["notes"] = Strings(Notes),
        };
        if (physicalBeforeJson is not null)
        {
            manifest["physicalDisksBeforeRemoval"] = physicalBeforeJson;
        }

        if (tiersJson is not null)
        {
            manifest["tiers"] = tiersJson;
        }

        if (writesAfter is not null)
        {
            manifest["clean"] = false;
            manifest["shutdown"] = "none in the images: every space was filled with the content seed and read back; then the ranges in \"writesAfter\" were written " +
                "again with their seed (write-through, every write acknowledged), and at once a VSS shadow copy of the work volume froze all members at one " +
                "moment, with the pool online, the spaces attached and the write-back caches possibly not destaged. The members are the shadow's copies of the " +
                "fixed .vhd work members without their footer (.raw). pool, physicalDisks and virtualDisks were read from the live pool after the shadow copy.";
            manifest["writesAfter"] = writesAfter;
            content["note"] = "Windows' view after replay: every space holds the content seed from offset 0 to its Size, except the \"writesAfter\" ranges, which hold " +
                "their own seed. The unit's space field is the virtual disk's \"spaceIndex\".";
        }

        WriteJson(manifestPath, manifest);
        Step($"DONE {Image} {manifestPath}");
        return $"DONE {Image} {manifestPath}";
    }

    /// <summary>The pool's physical disks as JSON, each with the member file it is (looked up by UniqueId, so a lost disk still maps).</summary>
    private JsonArray PhysicalJson(ManagementObject pool, Dictionary<string, int> memberOf) =>
        new([.. PhysicalDisksOf(pool).Select(d =>
        {
            var json = ToJson(d);
            if (memberOf.TryGetValue(Text(d["UniqueId"]), out var member))
            {
                json["memberFile"] = Path.GetFileName(Member(member));
            }

            return (JsonNode)json;
        })]);

    /// <summary>
    /// The degraded scenario: picks a member (not member 0) that holds extents of every space, stops the pool from retiring it, detaches
    /// it from the live pool, and writes every space again with the next seed, so that the pool records the missing columns. The spaces'
    /// JSON keeps the extents from before the removal as "extentsBeforeRemoval". Returns the removed member, the seed now written and the
    /// physical disks as they were before the removal.
    /// </summary>
    private (int Removed, uint Seed, JsonArray PhysicalBefore) Degrade(ManagementObject pool, List<VirtualDisk?> attached, Dictionary<string, int> memberOf, JsonArray spaces, List<SpacePlan> plans)
    {
        var used = spaces.Select(s => s!["extents"]!.AsArray().Select(e => Text(e!["PhysicalDiskUniqueId"]?.GetValue<string>())).ToHashSet(StringComparer.OrdinalIgnoreCase)).ToList();
        var removed = Enumerable.Range(1, _members - 1)
            .FirstOrDefault(i => used.All(u => u.Contains(memberOf.FirstOrDefault(m => m.Value == i).Key ?? "")), -1);
        if (removed < 0)
        {
            throw new IOException("No member other than member 0 holds extents of every space.");
        }

        SetRetireMissing(pool, RetireMissingPhysicalDisks.Never);
        var physicalBefore = PhysicalJson(pool, memberOf);
        attached[removed]!.Dispose();
        attached[removed] = null;
        Step($"member {removed} detached from the live pool");

        var uniqueId = memberOf.First(m => m.Value == removed).Key;
        for (var attempt = 0; attempt < 60; attempt++)
        {
            var disk = PhysicalDisksOf(pool).FirstOrDefault(d => Text(d["UniqueId"]).Equals(uniqueId, StringComparison.OrdinalIgnoreCase));
            if (disk is null || ((ushort[]?)disk["OperationalStatus"] ?? []).Any(s => s != 2))
            {
                Step($"member {removed}: {(disk is null ? "no longer listed" : "OperationalStatus " + string.Join(',', (ushort[]?)disk["OperationalStatus"] ?? []))}");
                break;
            }

            Sleep(1);
        }

        var seed = _seed + 1;
        var spaceObjects = VirtualDisksOf(pool);
        for (var i = 0; i < spaces.Count; i++)
        {
            var json = spaces[i]!.AsObject();
            var space = spaceObjects.Single(s => Text(s["UniqueId"]).Equals(json["UniqueId"]!.GetValue<string>(), StringComparison.OrdinalIgnoreCase));
            var index = json["spaceIndex"]!.GetValue<uint>();
            var ranges = Fill(space, index, seed, plans[i].Ranges);
            var after = SpaceJson(space, index, seed, ranges, plans[i].Ranges is not null);
            after["extentsBeforeRemoval"] = json["extents"]!.DeepClone();
            spaces[i] = after;
        }

        return (removed, seed, physicalBefore);
    }

    /// <summary>
    /// The cut-off: writes <see cref="DirtyRanges"/> of every space again with <paramref name="seed"/>, then at once takes a VSS shadow
    /// copy of the work volume and copies every work member from it, without the .vhd footer, to its delivered .raw. Returns the
    /// "writesAfter" entries.
    /// </summary>
    private JsonArray CutOff(ManagementObject pool, JsonArray spaces, uint seed)
    {
        var writes = new JsonArray();
        var spaceObjects = VirtualDisksOf(pool);
        foreach (var json in spaces.Select(s => s!.AsObject()))
        {
            var space = spaceObjects.Single(s => Text(s["UniqueId"]).Equals(json["UniqueId"]!.GetValue<string>(), StringComparison.OrdinalIgnoreCase));
            var index = json["spaceIndex"]!.GetValue<uint>();
            foreach (var (offset, length) in Fill(space, index, seed, DirtyRanges))
            {
                writes.Add(new JsonObject { ["spaceIndex"] = index, ["offset"] = offset, ["length"] = length, ["seed"] = seed });
            }
        }

        Step("writes after the fill done; shadow copy");
        using (var shadow = ShadowCopy.Create(WorkDir))
        {
            Step($"shadow {shadow.DeviceObject}");
            var buffer = new byte[ChunkSize];
            for (var i = 0; i < _members; i++)
            {
                using var source = new FileStream(shadow.PathOf(WorkMember(i)), FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 0, FileOptions.SequentialScan);
                using var target = new FileStream(Member(i), FileMode.CreateNew, FileAccess.Write, FileShare.None, 0);
                var remaining = source.Length - 512;   // the fixed .vhd's footer
                while (remaining > 0)
                {
                    var count = (int)Math.Min(ChunkSize, remaining);
                    source.ReadExactly(buffer, 0, count);
                    target.Write(buffer, 0, count);
                    remaining -= count;
                }
            }
        }

        Step("members copied from the shadow; shadow deleted");
        return writes;
    }

    /// <summary>
    /// Fills a space through its raw device (completely, or only <paramref name="ranges"/>), reads it back, and returns the ranges written.
    /// Refuses a device that is not exactly that space (for the first fill, also one that is not empty).
    /// </summary>
    private List<(ulong Offset, ulong Length)> Fill(ManagementObject space, uint index, uint seed, IReadOnlyList<(ulong Offset, ulong Length)>? ranges)
    {
        space = Refresh(space);
        var size = (ulong)space["Size"];
        var disk = DiskOf(space);
        OnlineWritable(disk);
        disk = Refresh(disk);
        var number = Convert.ToInt32(disk["Number"], CultureInfo.InvariantCulture);
        if (Convert.ToUInt16(disk["BusType"], CultureInfo.InvariantCulture) != BusTypeSpaces
            || (ulong)disk["Size"] != size || disk["IsBoot"] is true || disk["IsSystem"] is true
            || Convert.ToUInt32(disk["NumberOfPartitions"], CultureInfo.InvariantCulture) != 0)
        {
            throw new IOException($"Disk {number} is not the new empty space {space["FriendlyName"]}; nothing was written (bus type {disk["BusType"]}, " +
                $"size {disk["Size"]} vs {size}, boot {disk["IsBoot"]}, system {disk["IsSystem"]}, partitions {disk["NumberOfPartitions"]}, style {disk["PartitionStyle"]}).");
        }

        var written = (ranges ?? [(0, size)]).Select(r => (r.Offset, Math.Min(r.Length, size - Math.Min(r.Offset, size)))).Where(r => r.Item2 != 0).ToList();
        Step($"space {index} {space["FriendlyName"]}: disk {number}, {size} bytes, writing {written.Sum(r => (decimal)r.Item2)} bytes, seed {seed}");
        var device = $@"\\.\PhysicalDrive{number}";
        var buffer = new byte[ChunkSize];
        using (var stream = new FileStream(device, FileMode.Open, FileAccess.ReadWrite, FileShare.ReadWrite, 0, FileOptions.WriteThrough))
        {
            foreach (var (start, length) in written)
            {
                stream.Position = (long)start;
                for (ulong offset = start; offset < start + length; offset += ChunkSize)
                {
                    var count = (int)Math.Min(ChunkSize, start + length - offset);
                    PositionCoded.Fill(buffer.AsSpan(0, count), offset, seed, index);
                    stream.Write(buffer, 0, count);
                }
            }

            stream.Flush(true);
            foreach (var (start, length) in written)
            {
                stream.Position = (long)start;
                for (ulong offset = start; offset < start + length; offset += ChunkSize)
                {
                    var count = (int)Math.Min(ChunkSize, start + length - offset);
                    stream.ReadExactly(buffer, 0, count);
                    var bad = PositionCoded.FirstMismatch(buffer.AsSpan(0, count), offset, seed, index);
                    if (bad >= 0)
                    {
                        throw new IOException($"Space {index} reads back wrong content at offset {offset + (ulong)bad}.");
                    }
                }
            }
        }

        Step($"space {index}: written and read back");
        return written;
    }

    /// <summary>
    /// Initialises a space as a GPT disk with one partition, formats it with <paramref name="fileSystem"/> (quick, Windows' default
    /// cluster size), writes <see cref="VolumeFiles"/>, flushes the volume, and returns the "fileSystem" JSON: the partition, the volume
    /// and every file read back (path, length, SHA-256). Refuses a device that is not exactly that space, or not empty.
    /// </summary>
    private JsonObject FormatWithFiles(ManagementObject space, uint index, string fileSystem)
    {
        space = Refresh(space);
        var size = (ulong)space["Size"];
        var disk = DiskOf(space);
        OnlineWritable(disk);
        disk = Refresh(disk);
        var number = Convert.ToInt32(disk["Number"], CultureInfo.InvariantCulture);
        if (Convert.ToUInt16(disk["BusType"], CultureInfo.InvariantCulture) != BusTypeSpaces
            || (ulong)disk["Size"] != size || disk["IsBoot"] is true || disk["IsSystem"] is true
            || Convert.ToUInt32(disk["NumberOfPartitions"], CultureInfo.InvariantCulture) != 0)
        {
            throw new IOException($"Disk {number} is not the new empty space {space["FriendlyName"]}; nothing was written.");
        }

        StorageCim.InitializeGpt(number);
        var letter = StorageCim.CreatePartitionWithLetter(number);
        StorageCim.Format(letter, fileSystem, $"{Name}-s{index}", null);
        Step($"space {index} {space["FriendlyName"]}: disk {number}, GPT, {fileSystem} on {letter}:");

        var root = $@"{letter}:\";
        foreach (var (path, write) in VolumeFiles())
        {
            var full = Path.Combine(root, path);
            Directory.CreateDirectory(Path.GetDirectoryName(full)!);
            Files.FlushWrite(full, write);
        }

        StorageCim.Flush(letter);
        var files = ManifestWalk.Walk(root, fileSystem == "ReFS", (item, from) =>
        {
            var entry = new JsonObject { ["path"] = item.FullName[from.Length..], ["directory"] = item is DirectoryInfo };
            if (item is FileInfo file)
            {
                entry["length"] = file.Length;
                entry["sha256"] = Seeded.FileSha(file.FullName);
            }

            return entry;
        });
        var (partition, volume) = StorageCim.PartitionAndVolume(letter);
        Step($"space {index}: {files.Count} entries written and read back");
        return new JsonObject
        {
            ["fileSystem"] = fileSystem,
            ["partitionStyle"] = "GPT",
            ["partition"] = ToJson(partition),
            ["volume"] = ToJson(volume),
            ["entries"] = files,
        };
    }

    /// <summary>
    /// The files every volume scenario writes: a small text file (resident in an NTFS file record), a UTF-8 name in a nested folder,
    /// 1 MiB of seeded bytes, and 300 MiB of seeded bytes, which crosses interleaves, columns and (on 1 GiB slabs) a slab boundary.
    /// </summary>
    private static IEnumerable<(string Path, Action<FileStream> Write)> VolumeFiles()
    {
        yield return ("readme.txt", s => Files.Append(s, Seeded.Ascii("Storage Spaces fixture volume.\r\n")));
        yield return (@"data\nested\æøå-unicode.txt", s => Files.Append(s, Seeded.Utf8("Navn med æ, ø og å.\n")));
        yield return (@"data\seeded-1m.bin", s => Files.Append(s, Seeded.Bytes(1 << 20, 1)));
        yield return (@"data\seeded-300m.bin", s =>
        {
            var random = new Random(300);
            var buffer = new byte[ChunkSize];
            for (var i = 0; i < 300; i++)
            {
                random.NextBytes(buffer);
                s.Write(buffer);
            }
        });
    }

    /// <summary>
    /// A space's JSON: the MSFT_VirtualDisk properties, its tiers, the physical extents and the position-coded content written
    /// (<paramref name="ranges"/> null for a space that holds a file system instead).
    /// </summary>
    private JsonObject SpaceJson(ManagementObject space, uint index, uint seed, List<(ulong Offset, ulong Length)>? ranges, bool partial)
    {
        var json = ToJson(Refresh(space));
        json["spaceIndex"] = index;
        if (ranges is not null)
        {
            json["contentSeed"] = seed;
            if (partial)
            {
                json["contentRanges"] = new JsonArray([.. ranges.Select(r => (JsonNode)new JsonObject { ["offset"] = r.Offset, ["length"] = r.Length })]);
            }
            else
            {
                json["contentLength"] = (ulong)space["Size"];
            }
        }

        var tiers = TiersOf(space);
        if (tiers.Count != 0)
        {
            json["tiers"] = new JsonArray([.. tiers.Select(t => (JsonNode)ToJson(t))]);
        }

        var extents = new JsonArray();
        Optional($"Get-PhysicalExtent of {space["FriendlyName"]}", () =>
        {
            foreach (var extent in PhysicalExtents(space))
            {
                extents.Add(ToJson(extent));
            }
        });
        json["extents"] = extents;
        return json;
    }
}
