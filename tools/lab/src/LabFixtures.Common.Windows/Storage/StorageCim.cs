using System.Management;
using System.Runtime.Versioning;

namespace LabFixtures.Storage;

/// <summary>
/// The Storage module's CIM classes (root/Microsoft/Windows/Storage), which Initialize-Disk, New-Partition, Format-Volume, Set-Disk and
/// Add-PartitionAccessPath wrap: the same methods with the same parameters, called without PowerShell.
/// </summary>
[SupportedOSPlatform("windows")]
public static class StorageCim
{
    private static ManagementScope Scope()
    {
        var scope = new ManagementScope(@"\\.\root\Microsoft\Windows\Storage");
        scope.Connect();
        return scope;
    }

    private static List<ManagementObject> Query(string wql)
    {
        using var searcher = new ManagementObjectSearcher(Scope(), new ObjectQuery(wql));
        return searcher.Get().Cast<ManagementObject>().ToList();
    }

    /// <summary>The MSFT_Disk of a disk number; the storage provider may need a moment after an attach to list it.</summary>
    private static ManagementObject Disk(int number)
    {
        for (var attempt = 0; ; attempt++)
        {
            var disk = Query($"SELECT * FROM MSFT_Disk WHERE Number = {number}").FirstOrDefault();
            if (disk is not null)
            {
                return disk;
            }

            if (attempt == 30)
            {
                throw new IOException($"Disk {number} is not listed by the storage provider.");
            }

            Thread.Sleep(1000);
        }
    }

    private static ManagementBaseObject Invoke(ManagementObject target, string method, IReadOnlyDictionary<string, object?> arguments, bool check = true)
    {
        var input = target.GetMethodParameters(method);
        foreach (var (name, value) in arguments)
        {
            input[name] = value;
        }

        var output = target.InvokeMethod(method, input, null);
        var result = Convert.ToUInt32(output["ReturnValue"], System.Globalization.CultureInfo.InvariantCulture);
        if (check && result != 0)
        {
            throw new IOException($"{target.ClassPath.ClassName}.{method} failed ({result}): {output["ExtendedStatus"]}");
        }

        return output;
    }

    internal static char Letter(object? value) => value switch
    {
        char c => c,
        ushort u => (char)u,
        string { Length: > 0 } s => s[0],
        _ => '\0',
    };

    /// <summary>Initialize-Disk -PartitionStyle GPT.</summary>
    public static void InitializeGpt(int diskNumber) => Invoke(Disk(diskNumber), "Initialize", new Dictionary<string, object?> { ["PartitionStyle"] = (ushort)2 });

    /// <summary>New-Partition -UseMaximumSize -AssignDriveLetter: any free letter, so several builds can run on one VM at once.</summary>
    public static char CreatePartitionWithLetter(int diskNumber)
    {
        var output = Invoke(Disk(diskNumber), "CreatePartition", new Dictionary<string, object?> { ["UseMaximumSize"] = true, ["AssignDriveLetter"] = true });
        var letter = output["CreatedPartition"] is ManagementBaseObject partition ? Letter(partition["DriveLetter"]) : '\0';
        for (var attempt = 0; letter == '\0' && attempt < 20; attempt++)
        {
            Thread.Sleep(500);
            letter = Query($"SELECT * FROM MSFT_Partition WHERE DiskNumber = {diskNumber}").Select(p => Letter(p["DriveLetter"])).FirstOrDefault(l => l != '\0');
        }

        return letter != '\0' ? letter : throw new IOException($"The new partition on disk {diskNumber} got no drive letter.");
    }

    /// <summary>The MSFT_Volume with a drive letter; a new partition's volume may need a moment to be listed.</summary>
    private static ManagementObject Volume(char letter)
    {
        for (var attempt = 0; ; attempt++)
        {
            var volume = Query("SELECT * FROM MSFT_Volume").FirstOrDefault(v => char.ToUpperInvariant(Letter(v["DriveLetter"])) == char.ToUpperInvariant(letter));
            if (volume is not null)
            {
                return volume;
            }

            if (attempt == 20)
            {
                throw new IOException($"No volume has the letter {letter}:.");
            }

            Thread.Sleep(500);
        }
    }

    /// <summary>The MSFT_Partition and MSFT_Volume of a drive letter (Get-Partition -DriveLetter, Get-Volume -DriveLetter).</summary>
    public static (ManagementObject Partition, ManagementObject Volume) PartitionAndVolume(char letter)
    {
        var partition = Query("SELECT * FROM MSFT_Partition").FirstOrDefault(p => char.ToUpperInvariant(Letter(p["DriveLetter"])) == char.ToUpperInvariant(letter))
            ?? throw new IOException($"No partition has the letter {letter}:.");
        return (partition, Volume(letter));
    }

    /// <summary>Write-VolumeCache: MSFT_Volume.Flush.</summary>
    public static void Flush(char letter) => Invoke(Volume(letter), "Flush", new Dictionary<string, object?>());

    /// <summary>Whether this Windows' MSFT_Volume.Format has a parameter (Format-Volume -DevDrive, -SHA256Checksums, -UseLargeFRS).</summary>
    public static bool FormatHas(string parameter)
    {
        using var volumeClass = new ManagementClass(Scope(), new ManagementPath("MSFT_Volume"), null);
        var input = volumeClass.GetMethodParameters("Format");
        return input.Properties.Cast<PropertyData>().Any(p => p.Name.Equals(parameter, StringComparison.OrdinalIgnoreCase));
    }

    /// <summary>
    /// Format-Volume: a quick format of the volume with the letter. <paramref name="extra"/> holds further Format parameters
    /// (SetIntegrityStreams, UseLargeFRS, SHA256Checksums, DevDrive); one this Windows lacks fails as Format-Volume would.
    /// </summary>
    public static void Format(char letter, string fileSystem, string label, int? allocationUnitSize, IReadOnlyDictionary<string, object?>? extra = null)
    {
        var arguments = new Dictionary<string, object?> { ["FileSystem"] = fileSystem, ["FileSystemLabel"] = label };
        if (allocationUnitSize is { } size)
        {
            arguments["AllocationUnitSize"] = (uint)size;
        }

        foreach (var (name, value) in extra ?? new Dictionary<string, object?>())
        {
            if (!FormatHas(name))
            {
                throw new NotSupportedException($"Format-Volume on this Windows has no {name} parameter.");
            }

            arguments[name] = value;
        }

        Invoke(Volume(letter), "Format", arguments);
    }

    /// <summary>
    /// An attached image built elsewhere (an upgrade source, a cut-off copy to read back): online and writable, and the drive letter of
    /// its largest partition (one is assigned if needed). Mounting it writable lets the driver replay its log or upgrade the volume.
    /// </summary>
    public static char MountExisting(int diskNumber)
    {
        var disk = Disk(diskNumber);
        try { Invoke(disk, "Online", new Dictionary<string, object?>(), check: false); } catch (ManagementException) { }
        try { Invoke(disk, "SetAttributes", new Dictionary<string, object?> { ["IsReadOnly"] = false }, check: false); } catch (ManagementException) { }

        ManagementObject Largest() =>
            Query($"SELECT * FROM MSFT_Partition WHERE DiskNumber = {diskNumber}").OrderByDescending(p => Convert.ToUInt64(p["Size"], System.Globalization.CultureInfo.InvariantCulture)).FirstOrDefault()
            ?? throw new IOException($"Disk {diskNumber} has no partition.");

        var partition = Largest();
        var letter = Letter(partition["DriveLetter"]);
        if (letter == '\0')
        {
            Invoke(partition, "AddAccessPath", new Dictionary<string, object?> { ["AssignDriveLetter"] = true });
            for (var attempt = 0; letter == '\0' && attempt < 20; attempt++)
            {
                letter = Letter(Largest()["DriveLetter"]);
                if (letter == '\0')
                {
                    Thread.Sleep(500);
                }
            }
        }

        return letter != '\0' ? letter : throw new IOException($"The largest partition of disk {diskNumber} got no drive letter.");
    }
}
