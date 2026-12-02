using System.Text.Json.Nodes;

namespace LabFixtures.Builder;

/// <summary>
/// Every file and directory under a root, read back through Windows as the PowerShell builders' Get-Manifest did: each directory is
/// listed on its own (so names that differ only by case stay distinct), sorted by name in ordinal (UTF-16 code unit) order so the
/// manifest does not depend on the machine's culture or on NLS/ICU, hidden and system entries included, reparse points not entered, and
/// the directories walked with a stack. (The PowerShell builders sorted with Sort-Object -CaseSensitive, the culture's order, so manifests
/// from them can list names with punctuation or non-ASCII characters in a different order.)
/// </summary>
public static class ManifestWalk
{
    private static readonly EnumerationOptions All = new()
    {
        AttributesToSkip = 0,
        IgnoreInaccessible = false,
        RecurseSubdirectories = false,
        ReturnSpecialDirectories = false,
        MatchType = MatchType.Win32,
    };

    public static IReadOnlyList<FileSystemInfo> List(string directory) =>
        new DirectoryInfo(directory).EnumerateFileSystemInfos("*", All)
            .OrderBy(i => i.Name, StringComparer.Ordinal)
            .ToList();

    /// <param name="root">The root, ending with a backslash; paths in the manifest are relative to it.</param>
    /// <param name="skipSystemVolumeInformationEverywhere">ReFS skips the name in every directory, NTFS only at the root.</param>
    /// <param name="entry">Reads one entry back.</param>
    public static JsonArray Walk(string root, bool skipSystemVolumeInformationEverywhere, Func<FileSystemInfo, string, JsonObject> entry)
    {
        var entries = new JsonArray();
        var pending = new Stack<string>();
        pending.Push(root);
        while (pending.Count > 0)
        {
            var directory = pending.Pop();
            foreach (var item in List(directory))
            {
                if (item.Name.Equals("System Volume Information", StringComparison.OrdinalIgnoreCase)
                    && (skipSystemVolumeInformationEverywhere || directory.Equals(root, StringComparison.OrdinalIgnoreCase)))
                {
                    continue;
                }

                entries.Add(entry(item, root));
                if (item is DirectoryInfo && (item.Attributes & FileAttributes.ReparsePoint) == 0)
                {
                    pending.Push(item.FullName + "\\");
                }
            }
        }

        return entries;
    }

    /// <summary>
    /// The size the directory listing gives, taken again after the file was read back through this name: the file system refreshes
    /// the listing's copy of the size for the name a handle was opened through when it closes. The exact name is picked because a
    /// case-sensitive directory can match several.
    /// </summary>
    public static long ListedLength(FileInfo file)
    {
        var listed = file.Directory!.GetFiles(file.Name).Where(f => f.Name.Equals(file.Name, StringComparison.Ordinal)).ToList();
        return listed.Count == 1 ? listed[0].Length : file.Length;
    }
}
