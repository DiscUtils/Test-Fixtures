using System.Runtime.Versioning;
using System.Text;
using LabFixtures.Processes;

namespace LabFixtures.Builder;

/// <summary>
/// The one place the generators still start Windows PowerShell: the cmdlets of server roles that have no other documented API
/// (Data Deduplication: Enable-DedupVolume, Start-DedupJob, Get-DedupStatus; ReFS deduplication: Enable-ReFSDedup, Start-ReFSDedupJob,
/// Get-ReFSDedupStatus). Everything else is native code or Windows' own tools.
/// </summary>
[SupportedOSPlatform("windows")]
public static class RoleCmdlets
{
    /// <summary>Runs a script in Windows PowerShell; throws with its output when a command fails.</summary>
    public static string Run(string script)
    {
        const string prelude = "$ErrorActionPreference = 'Stop'\n$ProgressPreference = 'SilentlyContinue'\ntrap { [Console]::Out.WriteLine(\"ERROR: $($_.Exception.Message)\"); exit 1 }\n";
        var encoded = Convert.ToBase64String(Encoding.Unicode.GetBytes(prelude + script));
        var result = ToolRunner.Run("powershell.exe", ["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded]);
        if (result.ExitCode != 0)
        {
            throw new IOException($"PowerShell failed ({result.ExitCode}): {result.Output.Trim()}");
        }

        return result.Output.Trim();
    }

    public static bool HasCommand(string name) =>
        Run($"if (Get-Command {name} -ErrorAction SilentlyContinue) {{ 'yes' }} else {{ 'no' }}").EndsWith("yes", StringComparison.Ordinal);
}
