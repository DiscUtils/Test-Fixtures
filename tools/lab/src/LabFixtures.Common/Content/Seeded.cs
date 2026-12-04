using System.Security.Cryptography;
using System.Text;

namespace LabFixtures.Content;

/// <summary>
/// Content from seeds. <see cref="Random(int)"/> with a seed keeps .NET Framework's algorithm, so every builder writes the bytes the
/// PowerShell builders wrote (Get-Bytes) and the hashes of earlier datasets still match.
/// </summary>
public static class Seeded
{
    public static byte[] Bytes(int count, int seed)
    {
        var bytes = new byte[count];
        new Random(seed).NextBytes(bytes);
        return bytes;
    }

    public static byte[] Ascii(string text) => Encoding.ASCII.GetBytes(text);

    public static byte[] Utf8(string text) => Encoding.UTF8.GetBytes(text);

    public static string Sha(ReadOnlySpan<byte> bytes) => Convert.ToHexString(SHA256.HashData(bytes));

    public static string FileSha(string path)
    {
        using var stream = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(stream));
    }

    public static byte[] Join(params byte[][] parts)
    {
        var all = new byte[parts.Sum(p => p.Length)];
        var at = 0;
        foreach (var part in parts)
        {
            part.CopyTo(all, at);
            at += part.Length;
        }

        return all;
    }
}

/// <summary>File writes as the PowerShell builders made them.</summary>
public static class Files
{
    /// <summary>
    /// [IO.File]::WriteAllBytes of .NET Framework: create, write, close. Not .NET's File.WriteAllBytes, which preallocates the length
    /// first and so changes how the file system allocates the file (resident or not, runs).
    /// </summary>
    public static void WriteAllBytes(string path, byte[] bytes)
    {
        using var stream = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.Read, 4096);
        stream.Write(bytes);
    }

    /// <summary>Opens a file, runs the action on the stream and forces the file's data to disk (not the volume's metadata).</summary>
    public static void FlushWrite(string path, Action<FileStream> action)
    {
        using var stream = new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None, 4096);
        action(stream);
        stream.Flush(true);
    }

    public static void Append(FileStream stream, byte[] bytes)
    {
        stream.Position = stream.Length;
        stream.Write(bytes);
    }

    public static void WriteAt(FileStream stream, long position, byte[] bytes)
    {
        stream.Position = position;
        stream.Write(bytes);
    }

    public static void Directories(params string[] paths)
    {
        foreach (var path in paths)
        {
            Directory.CreateDirectory(path);
        }
    }

    /// <summary>Remove-Item -Force on a file: read-only files go too.</summary>
    public static void Delete(string path)
    {
        var attributes = File.GetAttributes(path);
        if ((attributes & FileAttributes.ReadOnly) != 0)
        {
            File.SetAttributes(path, attributes & ~FileAttributes.ReadOnly);
        }

        File.Delete(path);
    }
}
