using System.Runtime.Versioning;
using LabFixtures.Builder;

namespace LabFixtures.StorageSpaces;

[SupportedOSPlatform("windows")]
internal static class Program
{
    public const string DefaultWorkDir = @"C:\spaces-lab";

    public const string Usage = """
        spaces-fixture: builds one Storage Spaces fixture on a lab VM: a pool on member .vhdx files, virtual disks filled with
        position-coded content (every 512-byte unit holds its own offset), and a manifest of what Windows reports (pool, physical
        disks, virtual disks, physical extents). Runs elevated. Options take the PowerShell spelling as well (-Members 4).

        spaces-fixture [build] --scenario <s> --name <n> [options]
          --work-dir             default C:\spaces-lab
          --members              member disks (default 4; mirror3 5, parity2 7)
          --member-size-mb       member size, expandable .vhdx (default 8192, interleave 16384, dirtycache 7168 fixed; Windows pools 5 GB and up from 2016 on)
          --member-logical-sector 0 (512) | 512 | 4096: the members' logical sector size (4096 = 4K-native .vhdx; sector4k's default)
          --interleave           bytes per column stripe for the spaces that do not set their own (default 262144)
          --logical-sector       0 (Windows' default) | 512 | 4096: the pool's LogicalSectorSizeDefault
          --seed                 the content seed (default 1)
        spaces-fixture cleanup --work-dir <d> --name <n>   detach and delete <n>.* in <d>

        Scenarios (the space names are <name>-s1, <name>-s2, ...; sizes are requested, Windows rounds them up to whole slabs):
          simple       s1: simple, 1 column, 512 MiB; s2: simple, 3 columns, 1536 MiB
          mirror2      s1: two-way mirror, 2 columns, 1024 MiB
          parity       s1: single parity, 3 columns, 1024 MiB
          mirror3      s1: three-way mirror, 1 column, 1024 MiB (5 members)
          parity2      s1: dual parity, <members> columns, 1024 MiB; s2: the same with a 64 KiB interleave (7 members)
          multislab    s1: simple, 2 columns, 6 GiB; s2: two-way mirror, 2 columns, 4 GiB (several slabs per column)
          interleave   s1-s3: simple 2 columns at 16 KiB, 64 KiB, 16 MiB; s4-s6: two-way mirror 2 columns at the same;
                       s7-s8: single parity 3 columns at 64 KiB and 4 MiB (each 1024 MiB)
          thin         s1: thin simple, 2 columns; s2: thin two-way mirror, 2 columns; 4 GiB each, written only at [0, 256 MiB)
                       and [3 GiB, 3 GiB + 64 MiB)
          sector4k     s1: simple 2 columns; s2: two-way mirror 2 columns; s3: single parity 3 columns, on 4K-native members
          degraded     s1: two-way mirror 2 columns; s2: single parity 3 columns; filled, then a member (never member 0) holding
                       extents of both is detached from the live pool (RetireMissingPhysicalDisks Never) and both are written again
                       with seed + 1; the removed member is delivered too, marked "removed"
          tiered       s1: an SSD tier (two-way mirror, 1 column, 1 GiB) on members 0-1 and an HDD tier (the same, 2 GiB) on the others
          dirtycache   s1: single parity 3 columns (default write-back cache); s2: two-way mirror 2 columns (no cache);
                       filled, then [0, 128 MiB) and [512, 576 MiB) written again with seed + 1 and at once a VSS shadow copy of the
                       work volume taken: the members are <name>.dN.raw copied from the shadow (fixed .vhd work members, 7 GB),
                       an unclean pool ("clean": false, "writesAfter"). Server SKUs only (Win32_ShadowCopy).
          ntfs         s1: simple, 2 columns, 1024 MiB (position-coded); s2: two-way mirror, 2 columns, 3 GiB; s3: single parity,
                       3 columns, 2 GiB; s2 and s3 each a GPT disk with one NTFS partition holding a few files (readme.txt,
                       data\nested\æøå-unicode.txt, data\seeded-1m.bin, data\seeded-300m.bin); the space's "fileSystem" lists the
                       partition, the volume and every file with its SHA-256
          refs         the same with ReFS
        Every space is fixed (unless thin), filled completely (unless thin) and read back through Windows before the pool is shut
        down cleanly (virtual disks detached, pool read-only, members released). The members are <name>.d0.vhdx ... in the work
        folder; the manifest's "images" lists them with their SHA-256. The last output line is "DONE <member 0> <manifest>".
        """;

    private static int Main(string[] args) => GeneratorHost.Run(args, new GeneratorHost.Definition("spaces-fixture", DefaultWorkDir, Usage,
        reader => new SpacesBuilder(reader).Build())
    {
        Commands = WindowsCommands.For(DefaultWorkDir),
    });
}
