using System.Runtime.Versioning;
using LabFixtures.Builder;

namespace LabFixtures.Ntfs;

[SupportedOSPlatform("windows")]
internal static class Program
{
    public const string DefaultWorkDir = @"C:\ntfs-lab";

    public const string Usage = """
        ntfs-fixture: builds one NTFS test image on a lab VM, with a manifest Windows writes by reading the volume back.
        Runs elevated. Options take the PowerShell spelling (-ClusterSize 65536) as well as --cluster-size 65536.

        ntfs-fixture [build] --scenario <s> --name <n> [options]
          --scenario    kitchen | dedup | dirtydata | dirtynames | dirtymeta | readback
          --name        the image's name: <work-dir>\<name>.vhdx (.vhd for the cut-off scenarios), <name>.manifest.json, <name>.steps.log
          --work-dir    default C:\ntfs-lab
          --size-mb     the disk size, default 1024
          --cluster-size 512 | 1024 | ... | 65536, default 4096
          --large-frs   4 KiB file records instead of 1 KiB
          --source      readback: the gzipped raw copy in --work-dir
          --folder      write a clean scenario into an empty folder, without an image (a smoke test)
          --parts       kitchen: the parts to build, comma-separated (default all):
                        plain, largedir, frag, sparse, compressed, wof, ads, hardlinks, links, efs, objid, shortnames, casesens, ea, security
        ntfs-fixture as-system --work-dir <d> --name <n> -- <build options>   the build as LocalSystem (EFS needs it)
        ntfs-fixture cleanup --work-dir <d> --name <n>                        detach and delete <n>.* in <d>

        Scenarios:
          kitchen    every part on one volume, each in a folder named after it; 8.3 names switched on first. Parts a Windows version or
                     cluster size refuses go to the notes.
          dedup      Data Deduplication (FS-Data-Deduplication installed): copies, shared parts, text, zeros, an optimization job, then
                     two optimized files written to again.
          dirtydata  files appended, overwritten, truncated, deleted, renamed and created after a volume flush, data forced to disk per
                     file but no volume flush, then the image copied while mounted (a crash-consistent copy of a fixed .vhd).
          dirtynames names deleted, renamed, moved and recreated, directories made, removed and renamed, 400 files added and 200 removed.
          dirtymeta  metadata only: attributes, times, a hard link, a stream, an EA, a symbolic link, an object id, a short name, a
                     security descriptor, compression, the sparse flag and case sensitivity changed without a volume flush.
          readback   Windows' own replay of a cut-off copy: expanded to <name>.vhd, mounted writable, listed. Nothing is written.
        The last output line is "DONE <image> <manifest>".
        """;

    private static int Main(string[] args) => GeneratorHost.Run(args, new GeneratorHost.Definition("ntfs-fixture", DefaultWorkDir, Usage,
        reader => new NtfsBuilder(reader).Build())
    {
        Switches = ["LargeFrs"],
        Commands = WindowsCommands.For(DefaultWorkDir),
    });
}
