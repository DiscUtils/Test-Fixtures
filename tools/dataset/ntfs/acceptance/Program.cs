using System.Security.Cryptography;
using System.Text.Json;
using DiscUtils.Core.WindowsSecurity.AccessControl;
using DiscUtils.Ntfs;
using DiscUtils.Partitions;
using DiscUtils.Streams;
using DiscUtils.Vhdx;

if (args.Length != 2) throw new ArgumentException("Expected source VHDX and new output VHDX.");
const string sourceHash = "95FA6B114622B18E3122E1A2ED98E308BF265661B45E11439D7FBDB0D19CCE39";
using (var source = File.OpenRead(args[0]))
{
    if (Convert.ToHexString(SHA256.HashData(source)) != sourceHash)
        throw new InvalidDataException("Unexpected source fixture.");
    source.Position = 0;
    using var copy = new FileStream(args[1], FileMode.CreateNew, FileAccess.Write);
    source.CopyTo(copy);
}

const string directory = "crosscheck";
const string aclPath = "crosscheck/f140";
const string sddl = "O:BAG:BAD:P(A;;FA;;;SY)(A;;FA;;;BA)(A;;FR;;;S-1-5-21-1708537768-746137067-1060284298-12345)";
var stamp = new DateTime(2001, 2, 3, 4, 5, 6, DateTimeKind.Utc);
var payload = new byte[] { 10, 20, 30 };
var partitionId = new Guid("49fbb73e-f598-4fa5-9c9a-fbc93cc848a3");
GuidPartitionInfo Partition(Disk disk)
{
    var layer = (DiskImageFile)disk.Layers.Single();
    if (layer.Information.HasParent || layer.Information.ActiveHeader.LogGuid != Guid.Empty)
        throw new InvalidDataException("Standalone VHDX with an inactive log required.");
    return disk.Partitions!.Partitions.OfType<GuidPartitionInfo>().Single(p => p.Identity == partitionId);
}
long sdsBefore, peakIndexBytes;
using (var file = File.Open(args[1], FileMode.Open, FileAccess.ReadWrite, FileShare.None))
using (var disk = new Disk(file, Ownership.None))
{
    using (var volume = Partition(disk).Open())
    using (var fs = new NtfsFileSystem(volume))
    {
        sdsBefore = fs.GetFileLength("$Secure:$SDS");
        fs.CreateDirectory(directory);
        for (int i = 0; i < 180; i++) fs.WriteAllBytes($"{directory}/f{i:D3}", payload);
        using (var index = fs.OpenFile(directory + ":$I30:$INDEX_ALLOCATION", FileMode.Open, FileAccess.Read))
            peakIndexBytes = index.Length;
        for (int i = 0; i < 140; i++) fs.DeleteFile($"{directory}/f{i:D3}");
        for (int i = 180; i < 260; i++) fs.OpenFile($"{directory}/f{i:D3}", FileMode.CreateNew).Dispose();
        fs.SetSecurity(aclPath, new RawSecurityDescriptor(sddl));
        fs.SetLastWriteTimeUtc("", stamp);
    }
    disk.Content.Flush();
}

// Reopen the finished standalone file read-only. Report only expectations actually checked.
using var input = File.OpenRead(args[1]);
using var check = new Disk(input, Ownership.None);
using var partition = Partition(check).Open();
using var cold = new NtfsFileSystem(partition);
var expected = Enumerable.Range(140, 120).Select(i => $"f{i:D3}").ToArray();
var names = cold.GetFileSystemEntries(directory).Select(p => p.Split('\\', '/').Last()).Order(StringComparer.Ordinal);
if (!expected.SequenceEqual(names) || cold.GetLastWriteTimeUtc("") != stamp || peakIndexBytes <= 0)
    throw new InvalidDataException("Directory contents, root timestamp or directory index growth mismatch.");
var files = expected.Select((name, i) =>
{
    var bytes = cold.ReadAllBytes($"{directory}/{name}");
    if (!bytes.SequenceEqual(i < 40 ? payload : Array.Empty<byte>()))
        throw new InvalidDataException($"Payload mismatch for {name}.");
    return new { name, length = bytes.Length, sha256 = Convert.ToHexString(SHA256.HashData(bytes)) };
}).ToArray();
long sdsAfter = cold.GetFileLength("$Secure:$SDS");
var security = cold.GetSecurity(aclPath).GetSddlForm(AccessControlSections.All);
if (security != new RawSecurityDescriptor(sddl).GetSddlForm(AccessControlSections.All) || sdsAfter <= sdsBefore)
    throw new InvalidDataException("Stored security descriptor or $SDS growth mismatch.");
Console.WriteLine(JsonSerializer.Serialize(new { directory, files, aclPath, sddl = security,
    rootWriteUtc = stamp.ToString("O"), sdsBefore, sdsAfter, peakIndexBytes,
    diskGuid = check.Partitions!.DiskGuid, partitionGuid = partitionId, label = cold.VolumeLabel }));
