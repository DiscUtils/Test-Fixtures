using System.Globalization;
using System.Management;
using System.Runtime.Versioning;
using System.Text.Json.Nodes;

namespace LabFixtures.Storage;

/// <summary>
/// The Storage Spaces side of the Storage module's CIM classes (root/Microsoft/Windows/Storage): what New-StoragePool, New-VirtualDisk,
/// Get-PhysicalExtent and Set-StoragePool call, with the same methods and parameters, without PowerShell.
/// </summary>
[SupportedOSPlatform("windows")]
public static class SpacesCim
{
    /// <summary>One virtual disk to create: MSFT_StoragePool.CreateVirtualDisk's parameters (0 or null = Windows' default).</summary>
    public sealed record SpaceSpec(
        string FriendlyName,
        ulong Size,
        string Resiliency,
        ushort Columns = 0,
        ushort DataCopies = 0,
        ushort Redundancy = 0,
        ulong Interleave = 0,
        bool Thin = false,
        ulong WriteCacheSize = 0);

    /// <summary>MSFT_PhysicalDisk.MediaType and MSFT_StorageTier.MediaType.</summary>
    public enum MediaType : ushort
    {
        Unspecified = 0,
        HDD = 3,
        SSD = 4,
        SCM = 5,
    }

    /// <summary>MSFT_StoragePool.RetireMissingPhysicalDisks.</summary>
    public enum RetireMissingPhysicalDisks : ushort
    {
        Auto = 1,
        Always = 2,
        Never = 3,
    }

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

    private static string Quote(string value) => value.Replace("\\", "\\\\", StringComparison.Ordinal).Replace("'", "\\'", StringComparison.Ordinal);

    private static ManagementBaseObject Invoke(ManagementObject target, string method, IReadOnlyDictionary<string, object?> arguments, bool check = true)
    {
        var input = target.GetMethodParameters(method);
        foreach (var (name, value) in arguments)
        {
            input[name] = value;
        }

        var output = target.InvokeMethod(method, input, null);
        var result = Convert.ToUInt32(output["ReturnValue"], CultureInfo.InvariantCulture);
        if (check && result != 0)
        {
            var extended = output.Properties.Cast<PropertyData>().Any(p => p.Name == "ExtendedStatus") ? output["ExtendedStatus"] : null;
            var message = extended is ManagementBaseObject status ? status["Message"] : extended;
            throw new IOException($"{target.ClassPath.ClassName}.{method} failed ({result}): {message}");
        }

        return output;
    }

    /// <summary>The Storage Spaces subsystem ("Windows Storage on X" from Windows 10 on, "Storage Spaces on X" before).</summary>
    public static ManagementObject SubSystem() =>
        Query("SELECT * FROM MSFT_StorageSubSystem").FirstOrDefault(s =>
            ((s["FriendlyName"] as string) ?? "").StartsWith("Windows Storage", StringComparison.OrdinalIgnoreCase)
            || ((s["Model"] as string) ?? "").Contains("Spaces", StringComparison.OrdinalIgnoreCase))
        ?? throw new IOException("No Storage Spaces subsystem is listed.");

    /// <summary>The MSFT_PhysicalDisk of a disk number, once the provider lists it as poolable (a fresh attach may need a moment).</summary>
    public static ManagementObject PoolablePhysicalDisk(int diskNumber)
    {
        for (var attempt = 0; ; attempt++)
        {
            var disk = Query($"SELECT * FROM MSFT_PhysicalDisk WHERE DeviceId = '{diskNumber}'").FirstOrDefault();
            if (disk is not null && disk["CanPool"] is true)
            {
                return disk;
            }

            if (attempt == 60)
            {
                var reason = disk is null ? "not listed" : string.Join(',', (ushort[]?)disk["CannotPoolReason"] ?? []);
                throw new IOException($"Disk {diskNumber} cannot be pooled ({reason}).");
            }

            Thread.Sleep(1000);
        }
    }

    /// <summary>The non-primordial pool of that friendly name, if one exists.</summary>
    public static ManagementObject? TryPool(string friendlyName) =>
        Query($"SELECT * FROM MSFT_StoragePool WHERE FriendlyName = '{Quote(friendlyName)}' AND IsPrimordial = FALSE").FirstOrDefault();

    /// <summary>New-StoragePool: these physical disks only; <paramref name="logicalSectorSize"/> 0 keeps Windows' default.</summary>
    public static ManagementObject CreatePool(string friendlyName, IReadOnlyList<ManagementObject> physicalDisks, ulong logicalSectorSize = 0)
    {
        var arguments = new Dictionary<string, object?>
        {
            ["FriendlyName"] = friendlyName,
            ["PhysicalDisks"] = physicalDisks.Cast<ManagementBaseObject>().ToArray(),
        };
        if (logicalSectorSize != 0)
        {
            arguments["LogicalSectorSizeDefault"] = logicalSectorSize;
        }

        Invoke(SubSystem(), "CreateStoragePool", arguments);
        return TryPool(friendlyName) ?? throw new IOException($"The pool {friendlyName} was created but is not listed.");
    }

    /// <summary>New-VirtualDisk in the pool, then the created MSFT_VirtualDisk (friendly names are unique per fixture).</summary>
    public static ManagementObject CreateVirtualDisk(ManagementObject pool, SpaceSpec spec)
    {
        var arguments = new Dictionary<string, object?>
        {
            ["FriendlyName"] = spec.FriendlyName,
            ["Size"] = spec.Size,
            ["ResiliencySettingName"] = spec.Resiliency,
            ["ProvisioningType"] = (ushort)(spec.Thin ? 1 : 2),
        };
        if (spec.Columns != 0)
        {
            arguments["NumberOfColumns"] = spec.Columns;
        }

        if (spec.DataCopies != 0)
        {
            arguments["NumberOfDataCopies"] = spec.DataCopies;
        }

        if (spec.Redundancy != 0)
        {
            arguments["PhysicalDiskRedundancy"] = spec.Redundancy;
        }

        if (spec.Interleave != 0)
        {
            arguments["Interleave"] = spec.Interleave;
        }

        if (spec.WriteCacheSize != 0)
        {
            arguments["WriteCacheSize"] = spec.WriteCacheSize;
        }

        Invoke(pool, "CreateVirtualDisk", arguments);
        return Query($"SELECT * FROM MSFT_VirtualDisk WHERE FriendlyName = '{Quote(spec.FriendlyName)}'").SingleOrDefault()
            ?? throw new IOException($"The virtual disk {spec.FriendlyName} was created but is not listed (or not uniquely).");
    }

    /// <summary>Set-PhysicalDisk -MediaType: MSFT_PhysicalDisk.SetAttributes(MediaType) on a pooled disk.</summary>
    public static void SetMediaType(ManagementObject physicalDisk, MediaType mediaType) =>
        Invoke(physicalDisk, "SetAttributes", new Dictionary<string, object?> { ["MediaType"] = (ushort)mediaType });

    /// <summary>Set-StoragePool -RetireMissingPhysicalDisks.</summary>
    public static void SetRetireMissing(ManagementObject pool, RetireMissingPhysicalDisks value) =>
        Invoke(pool, "SetAttributes", new Dictionary<string, object?> { ["RetireMissingPhysicalDisks"] = (ushort)value });

    /// <summary>New-StorageTier in the pool (MSFT_StoragePool.CreateStorageTier), then the created MSFT_StorageTier.</summary>
    public static ManagementObject CreateStorageTier(ManagementObject pool, string friendlyName, MediaType mediaType, string resiliency,
        ushort columns = 0, ushort dataCopies = 0, ushort redundancy = 0, ulong interleave = 0)
    {
        var arguments = new Dictionary<string, object?>
        {
            ["FriendlyName"] = friendlyName,
            ["MediaType"] = (ushort)mediaType,
            ["ResiliencySettingName"] = resiliency,
        };
        if (columns != 0)
        {
            arguments["NumberOfColumns"] = columns;
        }

        if (dataCopies != 0)
        {
            arguments["NumberOfDataCopies"] = dataCopies;
        }

        if (redundancy != 0)
        {
            arguments["PhysicalDiskRedundancy"] = redundancy;
        }

        if (interleave != 0)
        {
            arguments["Interleave"] = interleave;
        }

        Invoke(pool, "CreateStorageTier", arguments);
        return Query($"SELECT * FROM MSFT_StorageTier WHERE FriendlyName = '{Quote(friendlyName)}'").SingleOrDefault()
            ?? throw new IOException($"The storage tier {friendlyName} was created but is not listed (or not uniquely).");
    }

    /// <summary>New-VirtualDisk -StorageTiers -StorageTierSizes: a tiered space (its resiliency and columns come from the tiers).</summary>
    public static ManagementObject CreateTieredVirtualDisk(ManagementObject pool, string friendlyName, IReadOnlyList<ManagementObject> tiers, IReadOnlyList<ulong> tierSizes)
    {
        Invoke(pool, "CreateVirtualDisk", new Dictionary<string, object?>
        {
            ["FriendlyName"] = friendlyName,
            ["StorageTiers"] = tiers.Cast<ManagementBaseObject>().ToArray(),
            ["StorageTierSizes"] = tierSizes.ToArray(),
        });
        return Query($"SELECT * FROM MSFT_VirtualDisk WHERE FriendlyName = '{Quote(friendlyName)}'").SingleOrDefault()
            ?? throw new IOException($"The virtual disk {friendlyName} was created but is not listed (or not uniquely).");
    }

    /// <summary>The storage tiers of a pool or a virtual disk.</summary>
    public static List<ManagementObject> TiersOf(ManagementObject item) => Associated(item, "MSFT_StorageTier");

    /// <summary>The object read again (its properties as they are now).</summary>
    public static ManagementObject Refresh(ManagementObject item)
    {
        item.Get();
        return item;
    }

    private static List<ManagementObject> Associated(ManagementObject item, string resultClass) =>
        Query($"ASSOCIATORS OF {{{item.Path.RelativePath}}} WHERE ResultClass = {resultClass}");

    public static List<ManagementObject> PhysicalDisksOf(ManagementObject pool) => Associated(pool, "MSFT_PhysicalDisk");

    public static List<ManagementObject> VirtualDisksOf(ManagementObject pool) => Associated(pool, "MSFT_VirtualDisk");

    /// <summary>The MSFT_Disk a virtual disk is exposed as (a new space may need a moment to show up).</summary>
    public static ManagementObject DiskOf(ManagementObject virtualDisk)
    {
        for (var attempt = 0; ; attempt++)
        {
            var disk = Associated(virtualDisk, "MSFT_Disk").FirstOrDefault();
            if (disk is not null)
            {
                return disk;
            }

            if (attempt == 30)
            {
                throw new IOException($"The virtual disk {virtualDisk["FriendlyName"]} has no disk.");
            }

            Thread.Sleep(1000);
        }
    }

    /// <summary>The disk online and writable (Set-Disk -IsOffline $false -IsReadOnly $false); both are no-ops when already so.</summary>
    public static void OnlineWritable(ManagementObject disk)
    {
        if (disk["IsOffline"] is true)
        {
            Invoke(disk, "Online", new Dictionary<string, object?>());
        }

        if (disk["IsReadOnly"] is true)
        {
            Invoke(disk, "SetAttributes", new Dictionary<string, object?> { ["IsReadOnly"] = false });
        }
    }

    /// <summary>Get-PhysicalExtent of a virtual disk: MSFT_PhysicalExtent objects (column, copy, offsets, size, physical disk).</summary>
    /// <remarks>
    /// Windows 8.1 and Server 2012 R2 (and 2012) have neither the method nor a Get-PhysicalExtent cmdlet ("This method is not implemented in
    /// any class"); the caller records that as a note.
    /// </remarks>
    public static ManagementBaseObject[] PhysicalExtents(ManagementObject virtualDisk) =>
        Invoke(virtualDisk, "GetPhysicalExtent", new Dictionary<string, object?>())["PhysicalExtents"] as ManagementBaseObject[] ?? [];

    /// <summary>A property's value, or null when this Windows version's class does not have it (MSFT_StoragePool.Version on Server 2012).</summary>
    public static object? TryProperty(ManagementBaseObject item, string name) =>
        item.Properties.Cast<PropertyData>().FirstOrDefault(p => p.Name == name)?.Value;

    /// <summary>
    /// Disconnect-VirtualDisk, after Set-VirtualDisk -IsManualAttach $true (so the pool does not attach it again); the return value of
    /// Detach (0 = detached).
    /// </summary>
    public static uint Detach(ManagementObject virtualDisk)
    {
        Invoke(virtualDisk, "SetAttributes", new Dictionary<string, object?> { ["IsManualAttach"] = true });
        return Convert.ToUInt32(Invoke(virtualDisk, "Detach", new Dictionary<string, object?>(), check: false)["ReturnValue"], CultureInfo.InvariantCulture);
    }

    /// <summary>Set-StoragePool -IsReadOnly $true: the pool's configuration committed and no longer written.</summary>
    public static void SetReadOnly(ManagementObject pool) => Invoke(pool, "SetAttributes", new Dictionary<string, object?> { ["IsReadOnly"] = true });

    /// <summary>
    /// Every property of a CIM object with a value, as JSON: numbers and strings as they are, arrays as arrays; embedded objects are
    /// left out. Enumerations keep their raw values (the parser's tests compare raw values).
    /// </summary>
    public static JsonObject ToJson(ManagementBaseObject item)
    {
        var json = new JsonObject();
        foreach (var property in item.Properties.Cast<PropertyData>().OrderBy(p => p.Name, StringComparer.Ordinal))
        {
            if (property.Value is null || property.Type == CimType.Object)
            {
                continue;
            }

            json[property.Name] = property.Value is Array array
                ? new JsonArray([.. array.Cast<object?>().Select(Value)])
                : Value(property.Value);
        }

        return json;
    }

    private static JsonNode? Value(object? value) => value switch
    {
        null => null,
        string s => JsonValue.Create(s),
        bool b => JsonValue.Create(b),
        byte n => JsonValue.Create(n),
        sbyte n => JsonValue.Create(n),
        short n => JsonValue.Create(n),
        ushort n => JsonValue.Create(n),
        int n => JsonValue.Create(n),
        uint n => JsonValue.Create(n),
        long n => JsonValue.Create(n),
        ulong n => JsonValue.Create(n),
        float n => JsonValue.Create(n),
        double n => JsonValue.Create(n),
        char c => JsonValue.Create(c.ToString()),
        _ => JsonValue.Create(Convert.ToString(value, CultureInfo.InvariantCulture)),
    };
}
