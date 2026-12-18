using System.Globalization;
using System.Management;
using System.Runtime.Versioning;

namespace LabFixtures.Storage;

/// <summary>
/// A VSS shadow copy of one volume (root\cimv2 Win32_ShadowCopy, as vssadmin create shadow): a point-in-time image of every file on the
/// volume at once, so files that are written together (a pool's member disks) are copied from one moment. Server SKUs only; deleted on
/// dispose.
/// </summary>
[SupportedOSPlatform("windows")]
public sealed class ShadowCopy : IDisposable
{
    private ManagementObject? _shadow;

    private ShadowCopy(ManagementObject shadow, string deviceObject)
    {
        _shadow = shadow;
        DeviceObject = deviceObject;
    }

    /// <summary>The shadow's device (\\?\GLOBALROOT\Device\HarddiskVolumeShadowCopyN); a file is read as DeviceObject + its path below the root.</summary>
    public string DeviceObject { get; }

    /// <summary>Win32_ShadowCopy.Create(Volume, "ClientAccessible") of the volume holding <paramref name="path"/>.</summary>
    public static ShadowCopy Create(string path)
    {
        var volume = Path.GetPathRoot(Path.GetFullPath(path)) ?? throw new ArgumentException($"{path} has no volume root.", nameof(path));
        var scope = new ManagementScope(@"\\.\root\cimv2");
        scope.Connect();
        using var shadowClass = new ManagementClass(scope, new ManagementPath("Win32_ShadowCopy"), null);
        var input = shadowClass.GetMethodParameters("Create");
        input["Volume"] = volume;
        input["Context"] = "ClientAccessible";
        var output = shadowClass.InvokeMethod("Create", input, null);
        var result = Convert.ToUInt32(output["ReturnValue"], CultureInfo.InvariantCulture);
        if (result != 0)
        {
            throw new IOException($"Win32_ShadowCopy.Create({volume}) failed ({result}).");
        }

        var id = (string)output["ShadowID"];
        using var searcher = new ManagementObjectSearcher(scope, new ObjectQuery($"SELECT * FROM Win32_ShadowCopy WHERE ID = '{id}'"));
        var shadow = searcher.Get().Cast<ManagementObject>().SingleOrDefault() ?? throw new IOException($"The shadow copy {id} is not listed.");
        return new ShadowCopy(shadow, (string)shadow["DeviceObject"]);
    }

    /// <summary>The shadow's copy of a file on the volume.</summary>
    public string PathOf(string path)
    {
        var full = Path.GetFullPath(path);
        return DeviceObject + full[(Path.GetPathRoot(full)!.Length - 1)..];
    }

    public void Dispose()
    {
        _shadow?.Delete();
        _shadow?.Dispose();
        _shadow = null;
    }
}
