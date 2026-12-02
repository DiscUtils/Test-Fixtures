using System.Diagnostics;
using System.Runtime.Versioning;
using LabFixtures.Storage;
using Microsoft.Win32;

namespace LabFixtures.Builder;

/// <summary>
/// What both Windows generators share (LabBuilderCommon.ps1 of the PowerShell era) on top of <see cref="LabBuilderBase"/>: the volume's
/// drive letter, image creation, the cut-off copy, volume flushes, the OS name and driver versions.
/// </summary>
[SupportedOSPlatform("windows")]
public abstract class LabBuilder(string name, string workDir) : LabBuilderBase(name, workDir)
{
    /// <summary>The volume's drive letter (none in folder mode).</summary>
    public char? Letter { get; protected set; }

    /// <summary>The image the volume lives on while it is built (a separate .work file in the cut-off scenarios).</summary>
    protected string Work { get; set; } = "";

    /// <summary>The image delivered.</summary>
    protected string Image { get; set; } = "";

    protected bool Copied { get; set; }

    protected bool FolderMode { get; set; }

    /// <summary>Flushes the volume as Write-VolumeCache did (MSFT_Volume.Flush); nothing in folder mode.</summary>
    public void FlushVolume()
    {
        if (!FolderMode && Letter is { } letter)
        {
            StorageCim.Flush(letter);
        }
    }

    /// <summary>
    /// The crash-consistent copy: the image (<see cref="Work"/>) read while the volume is mounted, to <see cref="Image"/>. In folder mode
    /// there is no image: nothing is copied.
    /// </summary>
    public void CopyWorkImage(string? step = "copied while mounted")
    {
        if (FolderMode)
        {
            Copied = true;
            return;
        }

        using (var reader = new FileStream(Work, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
        using (var target = File.Create(Image))
        {
            reader.CopyTo(target, 4 << 20);
        }

        Copied = true;
        if (step is not null)
        {
            Step(step);
        }
    }

    /// <summary>"&lt;product&gt; &lt;version&gt; build &lt;build&gt;", read from the registry.</summary>
    public static string OsName()
    {
        using var key = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows NT\CurrentVersion");
        return $"{key?.GetValue("ProductName")} {Environment.OSVersion.Version} build {key?.GetValue("CurrentBuild")}";
    }

    /// <summary>A driver's file version (ntfs.sys, refs.sys) as Windows reports it.</summary>
    public static string? DriverVersion(string sys) =>
        FileVersionInfo.GetVersionInfo(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "drivers", sys)).FileVersion;

    /// <summary>A new virtual disk of <paramref name="sizeMB"/>: fixed (a .vhd the cut-off scenarios copy as a raw disk) or expandable.</summary>
    public static void CreateImage(string path, int sizeMB, bool fixedSize, uint physicalSectorSize = 0) =>
        VirtualDisk.Create(path, sizeMB, fixedSize, physicalSectorSize);
}
