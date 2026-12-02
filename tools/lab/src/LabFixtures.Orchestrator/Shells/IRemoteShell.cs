namespace LabFixtures.Orchestrator.Shells;

/// <summary>
/// The shell a VM runs commands in (what a transport's Exec reaches), and the conventions of its OS: where the generators and work
/// folders live, the generators' runtime and file name, path joining, quoting and the few commands the orchestrator needs. The
/// orchestrator writes no command line itself; it asks the VM's shell. A new shell is an implementation plus one entry in
/// <see cref="RemoteShells"/>.
/// </summary>
public interface IRemoteShell
{
    /// <summary>The name in recipes and on the command line ("cmd", "sh").</summary>
    string Name { get; }

    /// <summary>The .NET runtime identifier of the generators this OS runs ("win-x64", "linux-x64").</summary>
    string Runtime { get; }

    /// <summary>Where the generators are kept on the VM, one file per version.</summary>
    string ToolsFolder { get; }

    /// <summary>A generator's file name: "ntfs-fixture.exe" on Windows, "ext3-fixture" on Linux.</summary>
    string GeneratorFile(string generator);

    /// <summary>The default work folder of a generator on the VM.</summary>
    string DefaultWorkDir(string generator);

    /// <summary>A path on the VM: folder and name joined with the OS's separator.</summary>
    string Join(string folder, string name);

    /// <summary>One argument quoted for this shell.</summary>
    string Quote(string argument);

    /// <summary>A command line that runs a program with arguments.</summary>
    string Run(string program, IEnumerable<string> arguments) => string.Join(' ', new[] { Quote(program) }.Concat(arguments.Select(Quote)));

    /// <summary>Prints exactly "present" when the file exists, nothing otherwise.</summary>
    string IfExists(string path);

    /// <summary>Creates a folder (and its parents) unless it exists.</summary>
    string MakeDirectory(string path);

    /// <summary>
    /// Moves an uploaded file into place unless the target exists (then the upload is deleted): another orchestrator may have put it
    /// there, and a running program cannot be replaced. Makes the target executable where that is a file mode.
    /// </summary>
    string InstallExecutable(string uploaded, string target);

    /// <summary>Lists the names (no folder) of the files in a folder that match a pattern with * wildcards.</summary>
    string List(string folder, string pattern);

    /// <summary>Prints a text file.</summary>
    string Print(string path);
}

/// <summary>The shells by name; "cmd" (Windows' OpenSSH Server default) unless a recipe VM or --shell says otherwise.</summary>
public static class RemoteShells
{
    private static readonly Dictionary<string, IRemoteShell> Registry = new(StringComparer.OrdinalIgnoreCase)
    {
        ["cmd"] = new CmdShell(),
        ["sh"] = new PosixShell(),
    };

    public const string Default = "cmd";

    public static IReadOnlyCollection<string> Names => Registry.Keys;

    public static IRemoteShell Get(string? name) =>
        Registry.TryGetValue(name ?? Default, out var shell)
            ? shell
            : throw new ArgumentException($"Unknown shell '{name}' (known: {string.Join(", ", Registry.Keys)}).");
}
