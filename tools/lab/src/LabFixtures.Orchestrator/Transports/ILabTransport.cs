namespace LabFixtures.Orchestrator.Transports;

/// <summary>A lab VM: the address to reach (a name or an IP address) and its name in the recipe (for the login and the name check).</summary>
public sealed record LabTarget(string Target, string VmName)
{
    public override string ToString() => Target == VmName ? Target : $"{VmName} ({Target})";
}

/// <summary>What a command left: its exit code and its output lines (standard error included, transport chatter removed).</summary>
public sealed record RemoteResult(int ExitCode, IReadOnlyList<string> Lines)
{
    public string Text => string.Join('\n', Lines);
}

/// <summary>
/// How the orchestrator reaches a lab VM: run a command in its default shell (cmd on Windows' OpenSSH Server) and copy files to and
/// from it. Remote paths are Windows paths on the VM (C:\ntfs-lab\x or C:/ntfs-lab/x).
/// </summary>
public interface ILabTransport
{
    LabTarget Target { get; }

    /// <summary>Runs a command; throws only when the VM could not be reached (the command's own exit code is in the result).</summary>
    RemoteResult Exec(string command);

    void Upload(string localPath, string remotePath);

    void Download(string remotePath, string localPath);
}

public sealed class TransportException(string message) : Exception(message);
