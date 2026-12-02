namespace LabFixtures.Orchestrator;

/// <summary>Where the orchestrator finds its recipes, the generators and the repository's dataset folder.</summary>
public static class LabPaths
{
    /// <summary>tools/lab: the folder holding LabFixtures.slnx, found upwards from the program (else the current folder).</summary>
    public static string ToolsRoot { get; } = FindToolsRoot();

    /// <summary>The Test-Fixtures repository (two levels above tools/lab).</summary>
    public static string RepositoryRoot => Path.GetFullPath(Path.Combine(ToolsRoot, "..", ".."));

    private static string FindToolsRoot()
    {
        foreach (var start in new[] { AppContext.BaseDirectory, Environment.CurrentDirectory })
        {
            for (var dir = new DirectoryInfo(start); dir is not null; dir = dir.Parent)
            {
                if (File.Exists(Path.Combine(dir.FullName, "LabFixtures.slnx")))
                {
                    return dir.FullName;
                }
            }
        }

        return Environment.CurrentDirectory;
    }

    /// <summary>
    /// A published generator file (ntfs-fixture.exe for win-x64, ext3-fixture for linux-x64): in --generators, LAB_GENERATORS, or the
    /// "generators" folder next to the orchestrator (where its build publishes them), each either in a &lt;runtime&gt; subfolder or directly.
    /// </summary>
    public static string Generator(string file, string runtime, string? folder)
    {
        var candidates = new[] { folder, Environment.GetEnvironmentVariable("LAB_GENERATORS"), Path.Combine(AppContext.BaseDirectory, "generators") }
            .Where(f => !string.IsNullOrEmpty(f))
            .SelectMany(f => new[] { Path.Combine(f!, runtime, file), Path.Combine(f!, file) })
            .ToList();
        return candidates.FirstOrDefault(File.Exists)
            ?? throw new FileNotFoundException($"{file} ({runtime}) was not found (looked in {string.Join(", ", candidates)}). Build the orchestrator, or publish the generator and pass --generators.");
    }

    /// <summary>The last component of a path written with either separator (a Windows path on the VM).</summary>
    public static string Leaf(string path) => path[(path.LastIndexOfAny(['\\', '/']) + 1)..];
}
