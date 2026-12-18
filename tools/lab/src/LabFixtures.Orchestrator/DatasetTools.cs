using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using LabFixtures.Content;

namespace LabFixtures.Orchestrator;

/// <summary>
/// A dataset's manifest.json: every file the tests may read, with its length (all but unused\ and logs\, documentation and scripts, and manifest.json itself),
/// sorted by path. The tests read only listed files, find them by name wherever they are in the folder, and require every listed file.
/// </summary>
public static class DatasetManifest
{
    private static bool Excluded(string relative) =>
        relative.StartsWith(@"unused" + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
        || relative.StartsWith("logs" + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
        || relative.Equals("manifest.json", StringComparison.OrdinalIgnoreCase)
        // Documentation and scripts are never listed (dataset/README.md).
        || Path.GetExtension(relative).ToLowerInvariant() is ".md" or ".ps1" or ".txt";

    public static IEnumerable<(string Relative, FileInfo File)> Files(string root) =>
        new DirectoryInfo(root).EnumerateFiles("*", new EnumerationOptions { RecurseSubdirectories = true, AttributesToSkip = 0 })
            .Select(f => (Relative: Path.GetRelativePath(root, f.FullName), File: f))
            .Where(f => !Excluded(f.Relative));

    public static void Write(string path, string? output)
    {
        var root = Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar);
        output ??= Path.Combine(root, "manifest.json");
        var files = Files(root).OrderBy(f => f.Relative, StringComparer.InvariantCultureIgnoreCase).ToList();
        var manifest = new JsonObject
        {
            ["note"] = @"The files of the test dataset (all but unused\ and logs\), written by lab-orchestrator manifest. The tests read only these.",
            ["files"] = new JsonArray([.. files.Select(f => (JsonNode?)new JsonObject { ["path"] = f.Relative.Replace('/', '\\'), ["length"] = f.File.Length })]),
        };
        JsonFiles.Write(output, manifest);
        Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0}: {1} files, {2:N1} GB", output, files.Count, files.Sum(f => f.File.Length) / 1073741824.0));
    }
}

/// <summary>A dataset as one zip archive (everything but unused\ and logs\), with &lt;archive&gt;.sha256 next to it, and back.</summary>
public static class DatasetArchive
{
    private static string Sha(string path)
    {
        using var stream = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(stream));
    }

    public static void Export(string path, string output)
    {
        var root = Path.GetFullPath(path).TrimEnd(Path.DirectorySeparatorChar);
        var outFull = Path.GetFullPath(output);
        if (outFull.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
        {
            throw new IOException($"The archive must not be inside {root}.");
        }

        if (File.Exists(outFull))
        {
            throw new IOException($"{outFull} exists; remove it first.");
        }

        var started = DateTime.Now;
        using (var zip = ZipFile.Open(outFull, ZipArchiveMode.Create))
        {
            foreach (var (relative, file) in DatasetManifest.Files(root).Concat(File.Exists(Path.Combine(root, "manifest.json")) ? [("manifest.json", new FileInfo(Path.Combine(root, "manifest.json")))] : []))
            {
                // The images are mostly zeros, which compress to almost nothing; the seeded random content does not compress.
                zip.CreateEntryFromFile(file.FullName, relative.Replace('\\', '/'), CompressionLevel.Optimal);
            }
        }

        var hash = Sha(outFull);
        File.WriteAllText(outFull + ".sha256", $"{hash}  {Path.GetFileName(outFull)}\r\n");
        Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0}: {1:N2} GB in {2:N0} min, SHA-256 {3}", outFull, new FileInfo(outFull).Length / 1073741824.0, (DateTime.Now - started).TotalMinutes, hash));
    }

    /// <summary>
    /// Checks the archive against its .sha256 file when there is one, then unpacks it. The default destination is the repository's
    /// dataset\ folder under the archive's base name without a "-lab" suffix: ntfs-lab.zip goes to dataset\ntfs.
    /// </summary>
    public static void Expand(string archive, string? dest)
    {
        archive = Path.GetFullPath(archive);
        dest ??= Path.Combine(LabPaths.RepositoryRoot, "dataset", System.Text.RegularExpressions.Regex.Replace(Path.GetFileNameWithoutExtension(archive), "-lab$", ""));
        if (File.Exists(archive + ".sha256"))
        {
            var expected = File.ReadLines(archive + ".sha256").First().Split([' ', '\t'], StringSplitOptions.RemoveEmptyEntries)[0];
            var actual = Sha(archive);
            if (!expected.Equals(actual, StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidDataException($"{archive} has SHA-256 {actual}, its .sha256 file says {expected}.");
            }
        }

        Directory.CreateDirectory(dest);
        if (Directory.EnumerateFileSystemEntries(dest).Any())
        {
            throw new IOException($"{dest} is not empty; empty it first.");
        }

        ZipFile.ExtractToDirectory(archive, dest);
        Console.WriteLine($"Unpacked to {dest} ({Directory.EnumerateFiles(dest, "*", SearchOption.AllDirectories).Count()} files). The DiscUtils tests read dataset\\<provider> of the Test-Fixtures checkout DISCUTILS_DATASET names.");
    }
}
