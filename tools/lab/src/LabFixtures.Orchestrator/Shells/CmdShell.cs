namespace LabFixtures.Orchestrator.Shells;

/// <summary>Windows' cmd.exe: the default shell of Windows' OpenSSH Server.</summary>
public sealed class CmdShell : IRemoteShell
{
    public string Name => "cmd";

    public string Runtime => "win-x64";

    public string ToolsFolder => @"C:\lab-tools";

    public string GeneratorFile(string generator) => $"{generator}-fixture.exe";

    public string DefaultWorkDir(string generator) => $@"C:\{generator}-lab";

    public string Join(string folder, string name) => $@"{folder.TrimEnd('\\', '/')}\{name}";

    /// <summary>cmd has no escape for a quote inside quotes; the arguments here never hold one.</summary>
    public string Quote(string argument) =>
        argument.Length == 0 || argument.Any(c => char.IsWhiteSpace(c) || c is '&' or '|' or '<' or '>' or '^' or '(' or ')') ? $"\"{argument}\"" : argument;

    public string IfExists(string path) => $"if exist {Quote(path)} (echo present)";

    public string MakeDirectory(string path) => $"if not exist {Quote(path)} mkdir {Quote(path)}";

    public string InstallExecutable(string uploaded, string target) =>
        $"if not exist {Quote(target)} (move /Y {Quote(uploaded)} {Quote(target)} > nul) else (del {Quote(uploaded)})";

    public string List(string folder, string pattern) => $"dir /b {Quote(Join(folder, pattern))}";

    public string Print(string path) => $"type {Quote(path)}";
}
