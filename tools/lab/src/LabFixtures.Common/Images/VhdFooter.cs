using System.Buffers.Binary;
using System.IO.Compression;
using System.Text;

namespace LabFixtures.Images;

/// <summary>Fixed-VHD footers: appending one to a raw disk (so Windows attaches it) and removing it again.</summary>
public static class VhdFooter
{
    /// <summary>
    /// Expands a gzipped raw disk to <paramref name="path"/> and appends a fixed-VHD footer (VHD spec: "conectix", fixed disk type 2,
    /// CHS geometry, ones'-complement checksum).
    /// </summary>
    public static void ExpandRawToVhd(string gzip, string path)
    {
        ulong size;
        using (var input = File.OpenRead(gzip))
        using (var unzip = new GZipStream(input, CompressionMode.Decompress))
        using (var output = File.Create(path))
        {
            unzip.CopyTo(output, 4 << 20);
            size = (ulong)output.Length;
        }

        if (size % 512 != 0)
        {
            throw new InvalidDataException($"{path} is {size} bytes long, not a whole number of sectors.");
        }

        using var append = new FileStream(path, FileMode.Append, FileAccess.Write);
        append.Write(Create(size));
    }

    public static byte[] Create(ulong size)
    {
        var sectors = Math.Min((long)(size / 512), 65535L * 16 * 255);
        long spt, heads, cylHeads;
        if (sectors >= 65535L * 16 * 63)
        {
            spt = 255;
            heads = 16;
            cylHeads = sectors / spt;
        }
        else
        {
            spt = 17;
            cylHeads = sectors / spt;
            heads = Math.Max((cylHeads + 1023) / 1024, 4);
            if (cylHeads >= heads * 1024 || heads > 16)
            {
                spt = 31;
                heads = 16;
                cylHeads = sectors / spt;
            }

            if (cylHeads >= heads * 1024)
            {
                spt = 63;
                heads = 16;
                cylHeads = sectors / spt;
            }
        }

        var cylinders = cylHeads / heads;
        var footer = new byte[512];
        var span = footer.AsSpan();
        Encoding.ASCII.GetBytes("conectix").CopyTo(span);
        BinaryPrimitives.WriteUInt32BigEndian(span[8..], 2);
        BinaryPrimitives.WriteUInt32BigEndian(span[12..], 0x10000);
        BinaryPrimitives.WriteUInt64BigEndian(span[16..], ulong.MaxValue);
        BinaryPrimitives.WriteUInt32BigEndian(span[24..], (uint)(DateTime.UtcNow - new DateTime(2000, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds);
        Encoding.ASCII.GetBytes("win ").CopyTo(span[28..]);
        BinaryPrimitives.WriteUInt32BigEndian(span[32..], 0xA0000);
        Encoding.ASCII.GetBytes("Wi2k").CopyTo(span[36..]);
        BinaryPrimitives.WriteUInt64BigEndian(span[40..], size);
        BinaryPrimitives.WriteUInt64BigEndian(span[48..], size);
        BinaryPrimitives.WriteUInt16BigEndian(span[56..], (ushort)cylinders);
        footer[58] = (byte)heads;
        footer[59] = (byte)spt;
        BinaryPrimitives.WriteUInt32BigEndian(span[60..], 2);
        Guid.NewGuid().ToByteArray().CopyTo(footer, 68);
        uint sum = 0;
        foreach (var b in footer)
        {
            sum += b;
        }

        BinaryPrimitives.WriteUInt32BigEndian(span[64..], ~sum);
        return footer;
    }

    /// <summary>
    /// A fixed .vhd is the raw disk plus a 512-byte footer ("conectix"). Removes the footer and renames the file to .raw; returns the
    /// new path (the same path when there was no footer).
    /// </summary>
    public static string StripToRaw(string vhdPath)
    {
        bool hasFooter;
        using (var stream = new FileStream(vhdPath, FileMode.Open, FileAccess.ReadWrite))
        {
            var tag = new byte[8];
            stream.Position = stream.Length - 512;
            stream.ReadExactly(tag);
            hasFooter = Encoding.ASCII.GetString(tag) == "conectix";
            if (hasFooter)
            {
                stream.SetLength(stream.Length - 512);
            }
        }

        if (!hasFooter)
        {
            return vhdPath;
        }

        var raw = Path.ChangeExtension(vhdPath, ".raw");
        File.Move(vhdPath, raw);
        return raw;
    }
}
