namespace LabFixtures.Orchestrator.Shells;

/// <summary>
/// A POSIX sh (Linux and other Unix VMs). The orchestrator's commands for it are plain sh; the generator decides whether it needs root
/// (sudo, or a root login).
/// </summary>
public sealed class PosixShell : IRemoteShell
{
    public string Name => "sh";

    public string Runtime => "linux-x64";

    public string ToolsFolder => "/var/tmp/lab-tools";

    public string GeneratorFile(string generator) => $"{generator}-fixture";

    public string DefaultWorkDir(string generator) => $"/var/tmp/{generator}-lab";

    public string Join(string folder, string name) => $"{folder.TrimEnd('/')}/{name}";

    /// <summary>Single quotes, with a quote inside closed, escaped and reopened.</summary>
    public string Quote(string argument) =>
        argument.Length > 0 && argument.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_' or '.' or '/' or ':' or '=' or ',' or '+' or '@')
            ? argument
            : "'" + argument.Replace("'", @"'\''", StringComparison.Ordinal) + "'";

    public string IfExists(string path) => $"if [ -e {Quote(path)} ]; then echo present; fi";

    public string MakeDirectory(string path) => $"mkdir -p {Quote(path)}";

    public string InstallExecutable(string uploaded, string target) =>
        $"if [ -e {Quote(target)} ]; then rm -f {Quote(uploaded)}; else chmod 755 {Quote(uploaded)} && mv {Quote(uploaded)} {Quote(target)}; fi";

    /// <summary>The pattern is left unquoted so the shell expands it; names only, nothing when nothing matches.</summary>
    public string List(string folder, string pattern) =>
        $"for f in {Quote(folder.TrimEnd('/'))}/{pattern}; do [ -e \"$f\" ] && basename \"$f\"; done; true";

    public string Print(string path) => $"cat {Quote(path)}";
}
