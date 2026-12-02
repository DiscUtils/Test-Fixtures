using System.Buffers.Binary;
using System.Text;

namespace LabFixtures.Images;

/// <summary>
/// A raw image as a lossless dynamic VHDX that stores only its non-zero 1 MiB blocks (every block with a non-zero byte is copied, so
/// the VHDX reads exactly as the source). Not file-system specific: used for the cut-off '.raw' captures, which are mostly zeros.
/// </summary>
public static class SparseVhdx
{
    private const long MiB = 1 << 20;
    private const long BlockSize = MiB;
    private const uint LogicalSector = 512;
    private const uint PhysicalSector = 4096;
    private static readonly uint[] Crc32CTable = BuildTable();

    /// <summary>Writes the VHDX; returns the blocks copied, in order.</summary>
    public static List<long> Write(string source, string destination)
    {
        var diskLength = new FileInfo(source).Length;
        if (diskLength % LogicalSector != 0)
        {
            throw new InvalidDataException("The source length is not a multiple of 512.");
        }

        var blockCount = (diskLength + BlockSize - 1) / BlockSize;
        var chunkRatio = (1L << 23) * LogicalSector / BlockSize;
        var batBytes = 8 * (blockCount + (blockCount - 1) / chunkRatio);
        var batLength = (batBytes + MiB - 1) / MiB * MiB;
        const long logOffset = MiB, metadataOffset = 2 * MiB, batOffset = 3 * MiB;
        var payloadOffset = batOffset + batLength;

        var head = new byte[MiB];
        Encoding.ASCII.GetBytes("vhdxfile").CopyTo(head, 0);
        Encoding.Unicode.GetBytes("LabFixtures SparseVhdx").CopyTo(head, 8);

        Guid fileWrite = Guid.NewGuid(), dataWrite = Guid.NewGuid();
        for (var copy = 1; copy <= 2; copy++)
        {
            var at = copy * 64 * 1024;
            Encoding.ASCII.GetBytes("head").CopyTo(head, at);
            BinaryPrimitives.WriteUInt64LittleEndian(head.AsSpan(at + 8), (ulong)copy);
            fileWrite.ToByteArray().CopyTo(head, at + 16);
            dataWrite.ToByteArray().CopyTo(head, at + 32);
            BinaryPrimitives.WriteUInt16LittleEndian(head.AsSpan(at + 66), 1);
            BinaryPrimitives.WriteUInt32LittleEndian(head.AsSpan(at + 68), (uint)MiB);
            BinaryPrimitives.WriteUInt64LittleEndian(head.AsSpan(at + 72), (ulong)logOffset);
            Seal(head, at, 4096);
        }

        for (var copy = 0; copy < 2; copy++)
        {
            var at = (192 + 64 * copy) * 1024;
            Encoding.ASCII.GetBytes("regi").CopyTo(head, at);
            BinaryPrimitives.WriteUInt32LittleEndian(head.AsSpan(at + 8), 2);
            Region(head, at + 16, new Guid("2DC27766-F623-4200-9D64-115E9BFD4A08"), batOffset, batLength);
            Region(head, at + 48, new Guid("8B7CA206-4790-4B9A-B8FE-575F050F886E"), metadataOffset, MiB);
            Seal(head, at, 64 * 1024);
        }

        var metadata = new byte[MiB];
        Encoding.ASCII.GetBytes("metadata").CopyTo(metadata, 0);
        BinaryPrimitives.WriteUInt16LittleEndian(metadata.AsSpan(10), 5);
        Item(metadata, 32, new Guid("CAA16737-FA36-4D43-B3B6-33F0AA44E76B"), 0x10000, 8, 4);
        Item(metadata, 64, new Guid("2FA54224-CD1B-4876-B211-5DBED83BF4B8"), 0x10008, 8, 6);
        Item(metadata, 96, new Guid("8141BF1D-A96F-4709-BA47-F233A8FAAB5F"), 0x10010, 4, 6);
        Item(metadata, 128, new Guid("CDA348C7-445D-4471-9CC9-E9885251C556"), 0x10014, 4, 6);
        Item(metadata, 160, new Guid("BECA12AB-B2E6-4523-93EF-C309E000C746"), 0x10018, 16, 6);
        BinaryPrimitives.WriteUInt32LittleEndian(metadata.AsSpan(0x10000), (uint)BlockSize);
        BinaryPrimitives.WriteUInt64LittleEndian(metadata.AsSpan(0x10008), (ulong)diskLength);
        BinaryPrimitives.WriteUInt32LittleEndian(metadata.AsSpan(0x10010), LogicalSector);
        BinaryPrimitives.WriteUInt32LittleEndian(metadata.AsSpan(0x10014), PhysicalSector);
        Guid.NewGuid().ToByteArray().CopyTo(metadata, 0x10018);

        var bat = new byte[batLength];
        var copied = new List<long>();

        using (var input = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.Read, 1, FileOptions.SequentialScan))
        using (var output = new FileStream(destination, FileMode.CreateNew, FileAccess.Write))
        {
            output.Write(head);
            output.Write(new byte[MiB]); // the log region, empty
            output.Write(metadata);
            output.Position = payloadOffset; // the BAT is written last, once the blocks are known

            var buffer = new byte[BlockSize];
            for (long block = 0; block < blockCount; block++)
            {
                Array.Clear(buffer);
                input.Position = block * BlockSize;
                input.ReadAtLeast(buffer, buffer.Length, throwOnEndOfStream: false);
                if (!buffer.AsSpan().ContainsAnyExcept((byte)0))
                {
                    continue;
                }

                BinaryPrimitives.WriteUInt64LittleEndian(bat.AsSpan((int)(8 * (block + block / chunkRatio))), (ulong)output.Position | 6UL);
                output.Write(buffer);
                copied.Add(block);
            }

            output.Position = batOffset;
            output.Write(bat);
        }

        return copied;
    }

    private static void Region(byte[] bytes, int at, Guid id, long offset, long length)
    {
        id.ToByteArray().CopyTo(bytes, at);
        BinaryPrimitives.WriteUInt64LittleEndian(bytes.AsSpan(at + 16), (ulong)offset);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 24), (uint)length);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 28), 1);
    }

    private static void Item(byte[] bytes, int at, Guid id, uint offset, uint length, uint flags)
    {
        id.ToByteArray().CopyTo(bytes, at);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 16), offset);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 20), length);
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 24), flags);
    }

    private static void Seal(byte[] bytes, int at, int length)
    {
        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 4), 0);
        var crc = 0xFFFFFFFF;
        for (var i = at; i < at + length; i++)
        {
            crc = Crc32CTable[(crc ^ bytes[i]) & 0xFF] ^ (crc >> 8);
        }

        BinaryPrimitives.WriteUInt32LittleEndian(bytes.AsSpan(at + 4), ~crc);
    }

    private static uint[] BuildTable()
    {
        var table = new uint[256];
        for (uint i = 0; i < 256; i++)
        {
            var value = i;
            for (var bit = 0; bit < 8; bit++)
            {
                value = (value & 1) != 0 ? (value >> 1) ^ 0x82F63B78 : value >> 1;
            }

            table[i] = value;
        }

        return table;
    }
}
