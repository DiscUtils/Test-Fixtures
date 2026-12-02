using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using DiscUtils.Ntfs;
using DiscUtils.Streams;
using DiscUtils.Vhdx;

bool pressure = args.Length == 2 && args[1] == "--pressure";
if (!pressure && args.Length != 1 && !(args.Length == 3 && args[1] == "--export-partition"))
{
    Console.Error.WriteLine("Usage: MirrorInspect IMAGE.vhdx [--pressure | --export-partition NEW.raw]");
    return 2;
}

using var input = File.OpenRead(args[0]);
using var disk = new Disk(input, Ownership.None);
var info = ((DiskImageFile)disk.Layers.Single()).Information;
if (info.HasParent || info.ActiveHeader.LogGuid != Guid.Empty)
    throw new InvalidDataException("A standalone VHDX with an inactive container log is required.");

var table = disk.Partitions ?? throw new InvalidDataException("A partition table is required.");
var partition = table.Partitions.Single(p =>
{
    using var candidate = p.Open();
    return NtfsFileSystem.Detect(candidate);
});
using var volume = partition.Open();
if (volume.CanWrite)
    throw new InvalidOperationException("Expected a read-only partition.");
if (args.Length == 3)
{
    using var copy = new FileStream(args[2], FileMode.CreateNew, FileAccess.Write);
    SparseStream.Pump(volume, copy);
    copy.SetLength(volume.Length);
}
var boot = new byte[512];
volume.Position = 0;
volume.ReadExactly(boot);
var journal = NtfsJournal.Analyze(volume);
using var fs = new NtfsFileSystem(volume, NtfsJournalMode.Ignore);
using var primary = fs.OpenFile(@"\$MFT", FileMode.Open, FileAccess.Read);
using var mirror = fs.OpenFile(@"\$MFTMirr", FileMode.Open, FileAccess.Read);
int recordSize = RecordSize(boot[0x40], fs.ClusterSize);
var mirrorHeader = ReadAt(primary, recordSize, recordSize);
var data = new FileSlot(mirrorHeader).Attribute(0x80);
if (data[8] != 1 || BinaryPrimitives.ReadInt64LittleEndian(data.AsSpan(16)) != 0)
    throw new InvalidDataException("Expected first nonresident $MFTMirr data extent.");
long allocated = BinaryPrimitives.ReadInt64LittleEndian(data.AsSpan(40));
long logical = BinaryPrimitives.ReadInt64LittleEndian(data.AsSpan(48));
long initialized = BinaryPrimitives.ReadInt64LittleEndian(data.AsSpan(56));
if (logical != mirror.Length || logical % recordSize != 0 || logical != initialized || allocated < logical)
    throw new InvalidDataException("Expected complete, initialized logical mirror slots.");

var volInfo = FileSlot.ResidentValue(new FileSlot(ReadAt(primary, 3L * recordSize, recordSize)).Attribute(0x70));
var records = new List<object>();
for (int i = 0; i < logical / recordSize; i++)
{
    long offset = (long)i * recordSize;
    var p = new FileSlot(ReadAt(primary, offset, recordSize));
    var m = new FileSlot(ReadAt(mirror, offset, recordSize));
    records.Add(new {
        slot = i, primary = p.Summary(), mirror = m.Summary(),
        rawEqual = p.Raw.AsSpan().SequenceEqual(m.Raw),
        fixedEqual = FileSlot.Equal(p.Fixed, m.Fixed),
        normalizedEqual = FileSlot.Equal(p.Normalized, m.Normalized),
        usedEqual = FileSlot.Equal(p.UsedBytes(), m.UsedBytes())
    });
}
var result = new {
    image = Path.GetFileName(args[0]), fileBytes = input.Length, diskBytes = disk.Capacity,
    partition.LastSector, info.Creator, info.LogicalSectorSize, info.PhysicalSectorSize, partition.FirstSector,
    volumeSerial = $"0x{BinaryPrimitives.ReadUInt64LittleEndian(boot.AsSpan(0x48)):X16}",
    fs.SectorSize, fs.ClusterSize, recordSize, indexBlockSize = RecordSize(boot[0x44], fs.ClusterSize),
    ntfsVersion = $"{volInfo[8]}.{volInfo[9]}", volumeFlags = BinaryPrimitives.ReadUInt16LittleEndian(volInfo.AsSpan(10)),
    journalStatus = journal.Status.ToString(), journal.Detail, journal.RecordsToRedo, journal.RecordsToUndo,
    journalChangedFileRecords = journal.FileRecordsChanged.Order(),
    logical, initialized, allocated, records
};
var options = new JsonSerializerOptions { WriteIndented = true };
if (pressure)
{
    using var bitmap = fs.OpenFile(@"\$MFT::$BITMAP", FileMode.Open, FileAccess.Read);
    var bits = ReadAt(bitmap, 0, (records.Count + 7) / 8);
    var baseFile = new FileSlot(ReadAt(primary, 0, recordSize));
    var references = new List<object>();
    if (baseFile.HasAttribute(0x20))
    {
        using var list = fs.OpenFile(@"\$MFT::$ATTRIBUTE_LIST", FileMode.Open, FileAccess.Read);
        if (list.Length > 1024 * 1024) throw new InvalidDataException("Unexpected MFT attribute list length.");
        byte[] entries = ReadAt(list, 0, checked((int)list.Length));
        for (int pos = 0; pos < entries.Length; )
        {
            var entry = entries.AsSpan(pos);
            if (entry.Length < 26) throw new InvalidDataException("Truncated attribute list entry.");
            int length = BinaryPrimitives.ReadUInt16LittleEndian(entry[4..]);
            int nameLength = 2 * entry[6], nameStart = entry[7];
            if (length < 26 || length > entry.Length || (nameLength > 0 && (nameStart < 26 || nameStart + nameLength > length)))
                throw new InvalidDataException("Invalid attribute list entry.");
            ulong reference = BinaryPrimitives.ReadUInt64LittleEndian(entry[16..]);
            references.Add(new { type = BinaryPrimitives.ReadUInt32LittleEndian(entry),
                name = nameLength == 0 ? "" : Encoding.Unicode.GetString(entry.Slice(nameStart, nameLength)),
                lowestVcn = BinaryPrimitives.ReadInt64LittleEndian(entry[8..]),
                slot = reference & 0xFFFFFFFFFFFFUL, sequence = reference >> 48,
                id = BinaryPrimitives.ReadUInt16LittleEndian(entry[24..]) });
            pos += length;
        }
    }
    var json = JsonSerializer.SerializeToNode(result)!.AsObject();
    json["pressure"] = JsonSerializer.SerializeToNode(new { mftLength = primary.Length,
        bitmapLength = bitmap.Length, primaryAllocated = Enumerable.Range(0, records.Count)
            .Select(i => (bits[i / 8] & (1 << (i % 8))) != 0), mftAttributeList = references });
    Console.WriteLine(json.ToJsonString(options));
}
else Console.WriteLine(JsonSerializer.Serialize(result, options));
return 0;

static byte[] ReadAt(Stream source, long offset, int count)
{
    source.Position = offset;
    var result = new byte[count];
    source.ReadExactly(result);
    return result;
}

static int RecordSize(byte code, long cluster)
{
    int signed = (sbyte)code;
    if (signed == 0 || signed < -30)
        throw new InvalidDataException("Invalid BPB record size.");
    return signed < 0 ? 1 << -signed : checked((int)(cluster * signed));
}

// Preserve the raw slot, the USA-restored slot, and a copy with the USA storage masked.
// Only FILE records have decoded equality. In particular a zero slot has no sequence or LSN.
sealed class FileSlot
{
    public byte[] Raw { get; }
    public byte[]? Fixed { get; }
    public byte[]? Normalized { get; }
    readonly List<byte[]> attributes = new();
    readonly string state;
    readonly ushort? usa;
    readonly int used;

    public FileSlot(byte[] bytes)
    {
        Raw = bytes;
        if (bytes.AsSpan().IndexOfAnyExcept((byte)0) < 0)
        {
            state = "zero";
            return;
        }
        if (!bytes.AsSpan(0, 4).SequenceEqual("FILE"u8))
            throw new InvalidDataException($"Unknown slot signature {Convert.ToHexString(bytes.AsSpan(0, 4))}.");

        int start = U16(bytes, 4);
        int count = U16(bytes, 6);
        int attrStart = U16(bytes, 20);
        used = I32(bytes, 24);
        if (start < 0x2a || count < 2 || start + count * 2 > Math.Min(attrStart, 510)
            || attrStart > used || used > bytes.Length || (count - 1) * 512 != bytes.Length)
            throw new InvalidDataException("Unsupported FILE/USA layout (expected 512-byte protection units).");
        usa = U16(bytes, start);
        Fixed = (byte[])bytes.Clone();
        for (int i = 1; i < count; i++)
        {
            int tail = i * 512 - 2;
            if (U16(bytes, tail) != usa)
                throw new InvalidDataException($"USA mismatch at byte {tail}.");
            bytes.AsSpan(start + i * 2, 2).CopyTo(Fixed.AsSpan(tail));
        }
        Normalized = (byte[])Fixed.Clone();
        Normalized.AsSpan(start, count * 2).Clear();
        state = (U16(bytes, 22) & 1) == 1 ? "in use" : "unused";
        int pos = attrStart;
        while (pos + 4 <= used)
        {
            if (I32(Fixed, pos) == -1)
                return;
            if (pos + 16 > used)
                break;
            int length = I32(Fixed, pos + 4);
            if (length < 16 || length > used - pos)
                break;
            attributes.Add(Fixed.AsSpan(pos, length).ToArray());
            pos += length;
        }
        throw new InvalidDataException("Invalid attribute list in FILE slot.");
    }

    public bool HasAttribute(int type) => attributes.Any(a => I32(a, 0) == type && a[9] == 0);

    public byte[] Attribute(int type) =>
        attributes.Single(a => I32(a, 0) == type && a[9] == 0);

    public static byte[] ResidentValue(byte[] attr)
    {
        if (attr[8] != 0)
            throw new InvalidDataException("Expected a resident attribute.");
        return attr.AsSpan(U16(attr, 20), I32(attr, 16)).ToArray();
    }

    public byte[]? UsedBytes() => Normalized?[..used];

    public static bool? Equal(byte[]? a, byte[]? b) =>
        a == null || b == null ? null : a.AsSpan().SequenceEqual(b);

    public object Summary()
    {
        var names = attributes.Where(a => I32(a, 0) == 0x30).Select(ResidentValue)
            .Select(v => Encoding.Unicode.GetString(v, 66, v[64] * 2));
        return new {
            state, names, baseRef = Fixed == null ? null : $"0x{BinaryPrimitives.ReadUInt64LittleEndian(Fixed.AsSpan(32)):X16}",
            flags = Fixed == null ? (int?)null : U16(Fixed, 22),
            sequence = Fixed == null ? (int?)null : U16(Fixed, 16),
            lsn = Fixed == null ? null : $"0x{BinaryPrimitives.ReadUInt64LittleEndian(Fixed.AsSpan(8)):X}",
            usa, usedBytes = used, attributes = attributes.Select(DescribeAttribute),
            fixedSha256 = Digest(Fixed), usedSha256 = Digest(UsedBytes()),
            rawSha256 = Convert.ToHexStringLower(SHA256.HashData(Raw)),
            normalizedSha256 = Normalized == null ? null : Convert.ToHexStringLower(SHA256.HashData(Normalized))
        };
    }

    static string? Digest(byte[]? bytes) =>
        bytes == null ? null : Convert.ToHexStringLower(SHA256.HashData(bytes));

    // Separate resident values and nonresident descriptors from alignment padding.
    // These are on-record values only. A mapping descriptor says nothing about bytes at its LCNs.
    static object DescribeAttribute(byte[] attr)
    {
        int type = I32(attr, 0), nameLength = attr[9] * 2;
        var name = nameLength == 0 ? "" : Encoding.Unicode.GetString(attr, U16(attr, 10), nameLength);
        bool resident = attr[8] == 0;
        byte[] value;
        if (resident)
        {
            value = ResidentValue(attr);
        }
        else
        {
            int runs = U16(attr, 32), end = runs;
            while (end < attr.Length && attr[end] != 0)
            {
                int header = attr[end++];
                int size = header & 15, offset = header >> 4;
                if (size == 0 || size > 8 || offset > 8)
                    throw new InvalidDataException("Invalid nonresident mapping pair.");
                end += size + offset;
            }
            // VCNs, compression unit, stream lengths and (when present) compressed size.
            int headerEnd = (U16(attr, 12) & 0x8001) != 0 ? 72 : 64;
            if (runs < headerEnd || end >= attr.Length)
                throw new InvalidDataException("Unsupported nonresident descriptor.");
            value = [.. attr.AsSpan(16, 16), .. attr.AsSpan(34, 2),
                     .. attr.AsSpan(40, headerEnd - 40), .. attr.AsSpan(runs, end - runs + 1)];
        }
        return new { type, name, id = U16(attr, 14), flags = U16(attr, 12), resident,
            indexed = resident ? (int?)attr[22] : null, valueSha256 = Digest(value),
            standardInfoWriteTime = type == 0x10 && resident && value.Length >= 16
                ? (long?)BinaryPrimitives.ReadInt64LittleEndian(value.AsSpan(8)) : null };
    }

    static int I32(byte[] bytes, int pos) => BinaryPrimitives.ReadInt32LittleEndian(bytes.AsSpan(pos));
    static ushort U16(byte[] bytes, int pos) => BinaryPrimitives.ReadUInt16LittleEndian(bytes.AsSpan(pos));
}
