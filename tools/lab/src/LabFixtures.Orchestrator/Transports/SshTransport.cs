using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using LabFixtures.Processes;

namespace LabFixtures.Orchestrator.Transports;

/// <summary>
/// The login to the lab VMs over SSH (one login serves both datasets). Set only by command-line options; there are no environment variables.
/// <list type="bullet">
/// <item>A VM listed in --key-hosts (default WIN2025) logs in with the SSH key --key (default ~/.ssh/refs_lab_ed25519) through OpenSSH's
/// ssh and scp.</item>
/// <item>Every other VM logs in with PuTTY's plink and pscp and the password file --password-file (default tools/lab/lab-password.txt; one
/// line, written by the user, never read here: its path is only handed to plink). plink is given the host keys the server offers on
/// each call (ssh-keyscan; trust on first use).</item>
/// <item>A VM name gets --domain appended (default ".localdomain"; "none" for bare names); an IP address is used as it is.
/// --user is the account (default lasse). --ssh-options adds options to ssh/scp for the key VMs.</item>
/// </list>
/// </summary>
public sealed partial class SshTransport(LabTarget target, SshSettings settings) : ILabTransport
{
    public LabTarget Target { get; } = target;

    private string Address
    {
        get
        {
            if (IPAddress.TryParse(Target.Target, out _))
            {
                return Target.Target;
            }

            return Target.Target + settings.Domain;
        }
    }

    private bool UsesKey => settings.KeyHosts.Any(h => h.Equals(Target.VmName, StringComparison.OrdinalIgnoreCase) || h.Equals(Target.Target, StringComparison.OrdinalIgnoreCase));

    private string Login => $"{settings.User}@{Address}";

    [GeneratedRegex(@"^\*\*|^#< CLIXML|^<Objs |^Using keyboard-interactive|^Keyboard-interactive|^Access granted|^Using username|^End of keyboard-interactive prompts")]
    private static partial Regex Chatter();

    private static List<string> Clean(string output)
    {
        var lines = output.Replace("\0", "", StringComparison.Ordinal).Replace("\r", "", StringComparison.Ordinal).Split('\n')
            .Where(l => !Chatter().IsMatch(l)).ToList();
        if (lines.Count > 0 && lines[^1].Length == 0)
        {
            lines.RemoveAt(lines.Count - 1);
        }

        return lines;
    }

    private string PasswordFile =>
        File.Exists(settings.PasswordFile) && new FileInfo(settings.PasswordFile).Length > 0
            ? settings.PasswordFile
            : throw new TransportException($"No lab password file at {settings.PasswordFile} (use --password-file, or an SSH key: --key-hosts).");

    /// <summary>plink -batch refuses an unknown host key: it is handed the keys the server offers now.</summary>
    private List<string> PlinkArguments()
    {
        var arguments = new List<string> { "-batch", "-pwfile", PasswordFile };
        var scan = ToolRunner.Run("ssh-keyscan", ["-T", "8", Address], encoding: Encoding.UTF8);
        var keys = string.Join('\n', scan.Lines.Where(l => l.Length > 0 && !l.StartsWith('#')));
        if (keys.Length > 0)
        {
            foreach (var line in ToolRunner.Run("ssh-keygen", ["-lf", "-"], input: keys + "\n", encoding: Encoding.UTF8).Lines)
            {
                var parts = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length > 1)
                {
                    arguments.AddRange(["-hostkey", parts[1]]);
                }
            }
        }

        return arguments;
    }

    private List<string> KeyArguments() => ["-i", settings.Key, "-o", "BatchMode=yes", .. settings.SshOptions];

    public RemoteResult Exec(string command)
    {
        if (UsesKey)
        {
            var result = ToolRunner.Run("ssh", [.. KeyArguments(), "-o", "ConnectTimeout=15", Login, command], encoding: Encoding.UTF8);
            var lines = Clean(result.Output);
            if (result.ExitCode == 255)
            {
                throw new TransportException($"ssh to {Address} failed: {string.Join(' ', lines)}");
            }

            return new RemoteResult(result.ExitCode, lines);
        }
        else
        {
            var result = ToolRunner.Run("plink", [.. PlinkArguments(), Login, command], encoding: Encoding.UTF8);
            var lines = Clean(result.Output);
            if (lines.Any(l => l.StartsWith("FATAL ERROR", StringComparison.Ordinal)))
            {
                throw new TransportException($"plink to {Address} failed: {string.Join(' ', lines)}");
            }

            return new RemoteResult(result.ExitCode, lines);
        }
    }

    private static string Slashes(string remotePath) => remotePath.Replace('\\', '/');

    private void Copy(string from, string to, string what)
    {
        var result = UsesKey
            ? ToolRunner.Run("scp", ["-q", .. KeyArguments(), from, to], encoding: Encoding.UTF8)
            : ToolRunner.Run("pscp", ["-q", .. PlinkArguments(), from, to], encoding: Encoding.UTF8);
        if (result.ExitCode != 0)
        {
            throw new TransportException($"{what} failed: {string.Join(' ', Clean(result.Output))}");
        }
    }

    // A Windows path: pscp wants "/C:/x", scp "C:/x". A Unix path ("/var/tmp/x") is passed as it is.
    private string Remote(string remotePath)
    {
        var path = Slashes(remotePath);
        return $"{Login}:{(UsesKey || path.StartsWith('/') ? "" : "/")}{path}";
    }

    public void Upload(string localPath, string remotePath) => Copy(localPath, Remote(remotePath), $"Copying {localPath} to {Target}");

    public void Download(string remotePath, string localPath) => Copy(Remote(remotePath), localPath, $"Copying {remotePath} from {Target}");
}

/// <summary>The SSH login settings: the options, else the defaults.</summary>
public sealed record SshSettings(string User, string Key, IReadOnlyList<string> KeyHosts, string PasswordFile, string Domain, IReadOnlyList<string> SshOptions)
{
    public static SshSettings From(Cli.ArgReader args)
    {
        static string[] Words(string? text) => (text ?? "").Split([' ', '\t'], StringSplitOptions.RemoveEmptyEntries);

        var domain = args.String("Domain") ?? ".localdomain";
        var keyHosts = args.List("KeyHosts") is { Count: > 0 } listed ? listed : ["WIN2025"];
        return new SshSettings(
            args.String("User") ?? "lasse",
            args.String("Key") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".ssh", "refs_lab_ed25519"),
            keyHosts,
            args.String("PasswordFile") ?? Path.Combine(LabPaths.ToolsRoot, "lab-password.txt"),
            domain.Equals("none", StringComparison.OrdinalIgnoreCase) ? "" : domain,
            Words(args.String("SshOptions")));
    }
}
