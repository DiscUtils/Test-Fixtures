using System.Text;

namespace LabFixtures.Content;

/// <summary>
/// The deduplication content of both builders: whole copies, shared parts, compressible text, zeros, a small file (below the role's
/// 32 KiB minimum), a file with an alternate stream and a large one. The file and stream writers are the builder's own.
/// </summary>
public static class DedupContent
{
    public static void Write(string root, Action<string, byte[]> writeFile, Action<string, string, byte[]> writeStream)
    {
        Files.Directories($"{root}d", $@"{root}d\sub");
        var block = Seeded.Bytes(1048576, 201);
        writeFile($@"{root}d\a.bin", block);
        writeFile($@"{root}d\b.bin", block);
        writeFile($@"{root}d\sub\c.bin", block);
        var text = Encoding.ASCII.GetBytes(string.Join("\r\n", Enumerable.Range(0, 40001).Select(i => $"line {i} of a compressible text file for the dedup lab image")));
        writeFile($@"{root}d\text1.txt", text);
        var text2 = (byte[])text.Clone();
        for (var i = 1000000; i < 1000100; i++)
        {
            text2[i] = 0x41;
        }

        writeFile($@"{root}d\text2.txt", text2);
        var half = Seeded.Bytes(524288, 202);
        writeFile($@"{root}d\mixed.bin", Seeded.Join(block, half, block[..262144]));
        writeFile($@"{root}d\zeros.bin", new byte[3145728]);
        writeFile($@"{root}d\unique.bin", Seeded.Bytes(5242880, 203));
        writeFile($@"{root}d\small.bin", Seeded.Bytes(20000, 204));
        writeFile($@"{root}d\withads.bin", block);
        writeStream($@"{root}d\withads.bin", "ads", Seeded.Bytes(100000, 205));
        var big = Seeded.Bytes(8388608, 206);
        writeFile($@"{root}d\big.bin", Seeded.Join(big, big, Seeded.Bytes(8388608, 207)));
    }
}
