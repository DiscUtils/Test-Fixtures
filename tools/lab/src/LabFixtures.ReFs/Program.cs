using System.Runtime.Versioning;
using LabFixtures.Builder;

namespace LabFixtures.ReFs;

[SupportedOSPlatform("windows")]
internal static class Program
{
    public const string DefaultWorkDir = @"C:\refs-lab";

    public const string Usage = """
        refs-fixture: builds one ReFS fixture image on a lab VM, with a manifest Windows writes by reading the volume back.
        Runs elevated. Options take the PowerShell spelling (-ClusterSize 65536) as well as --cluster-size 65536.

        refs-fixture [build] --scenario <s> --name <n> [options]
          --work-dir             default C:\refs-lab
          --size-mb              default 2048 (fixture: 4096, fixture-devdrive: 51200)
          --cluster-size         4096 | 65536
          --sha256               SHA-256 checksums (Format-Volume -SHA256Checksums)
          --kernel-format        CRC64 | SHA256 | XXH64: format with "refsutil kernelformat /mdc" (ReFS 3.14 builds that have it)
          --source               readback: the gzipped raw copy in --work-dir; upgrade: the source image's name
          --churn-seconds        dirtychurn: seconds of churn before the copy (60)
          --churn-seed, --churn-threads   dirtychurn and activity seeds (1), dirtychurn threads (8)
          --compress-after-idle-minutes   refsdedup: idle minutes before 'refsutil compression' (0 = none)
          --compress-by-clock    refsdedup, experimental: move the clock an hour forward for the compression run instead
          --compression          fixture: None | LZ4 | ZSTD ('refsutil compression /c' after compress_before)
          --compression-level    fixture: 0 (default) .. 22
          --compression-chunk-size  fixture: 0 (cluster size) or a power of two from 4096 to 64 MiB
          --cold-wait-minutes    fixture: idle minutes before compressing (35)
          --churn-operations     fixture-dirtyextent: create/delete operations so the log wraps (dirtywrap: 150000)
          --folder               write a scenario into an empty folder, without an image (a smoke test; not readback, upgrade,
                                 activity, fixture-devdrive)
        refs-fixture as-system --work-dir <d> --name <n> -- <build options>   the build as LocalSystem (EFS needs it)
        refs-fixture cleanup --work-dir <d> --name <n>                        detach and delete <n>.* in <d>

        Scenarios:
          kitchen      plain, casesens, rich, hardlinks, checksum, clone, clonemore and efs on one volume, each in its own folder.
          plain        directories, resident and non-resident files, a large directory, alternate streams, a hard link.
          casesens     case-sensitive directories with names that differ only by case.
          checksum     integrity streams on, alternate streams, stream snapshots, a hard link.
          clone, clonemore, hardlinks, efs, rich      clean scenarios (block clones, hard links, EFS, per-file integrity, reparse points, EAs).
          dirtyextend, dirtytables, dirtysnap, dirtynames, dirtyfrag, dirtyintegrity, dirtyclone, dirtyclonemore
                       changes after a volume flush, then a crash-consistent copy of a fixed .vhd while mounted.
          dirtyopen    extending writes on handles that stay open through the copy.
          dirtychurn   a separate process churns directories while the image is copied (a torn copy).
          dedup        Data Deduplication (FS-Data-Deduplication). refsdedup: ReFS deduplication and compression (Server 2025).
          upgrade      mounts an image built on an older VM (<work-dir>\<name>.vhdx), lists it, adds files.
          readback     Windows' own replay of a cut-off copy (expanded to <name>.vhd, mounted writable, listed).
          activity, dirtyactivity   forefst's Generate-FSActivity.ps1 recipe (copied to <work-dir> beforehand).
          fixture, fixture-ea, fixture-devdrive, fixture-dirty, fixture-dirtydata, fixture-dirtyextent, fixture-dirtystructure
                       the tools\fixtures builders of the ReFS repository; side files <name>.<suffix>.json next to the manifest.
        The last output line is "DONE <image> <manifest>".
        """;

    private static int Main(string[] args) => GeneratorHost.Run(args, new GeneratorHost.Definition("refs-fixture", DefaultWorkDir, Usage,
        reader => new ReFsBuilder(reader).Build())
    {
        Switches = ["Sha256", "CompressByClock"],
        Commands = new Dictionary<string, Func<Cli.ArgReader, int>>(WindowsCommands.For(DefaultWorkDir)) { ["churn"] = Churn.Run },
    });
}
