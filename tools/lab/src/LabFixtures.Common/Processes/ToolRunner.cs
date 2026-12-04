using System.Diagnostics;
using System.Globalization;
using System.Text;

namespace LabFixtures.Processes;

/// <summary>Runs Windows' own tools (fsutil, cipher, icacls, compact, refsutil, schtasks, ...) and collects stdout and stderr together.</summary>
public static class ToolRunner
{
    public sealed record Result(int ExitCode, string Output)
    {
        public IEnumerable<string> Lines => Output.Split('\n').Select(l => l.TrimEnd('\r'));
    }

    static ToolRunner() => Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);

    /// <summary>The console tools write their redirected output in the OEM code page.</summary>
    private static Encoding OemEncoding()
    {
        try
        {
            return Encoding.GetEncoding(CultureInfo.CurrentCulture.TextInfo.OEMCodePage);
        }
        catch (ArgumentException)
        {
            return Encoding.UTF8;
        }
    }

    public static Result Run(string exe, IEnumerable<string> arguments, string? input = null, string? workingDirectory = null, Encoding? encoding = null)
    {
        var info = Start(exe, encoding, input is not null, workingDirectory);
        foreach (var argument in arguments)
        {
            info.ArgumentList.Add(argument);
        }

        return Wait(info, input);
    }

    /// <summary>A command line passed as it is (cmd /c with its own quoting).</summary>
    public static Result RunRaw(string exe, string commandLine, string? input = null, Encoding? encoding = null)
    {
        var info = Start(exe, encoding, input is not null, null);
        info.Arguments = commandLine;
        return Wait(info, input);
    }

    /// <summary>
    /// cmd.exe /c with the command as one argument, quoted as Windows PowerShell 5.1 passed it (wrapped in quotes, inner quotes kept),
    /// so cmd strips the outer pair and sees the command unchanged.
    /// </summary>
    public static Result Cmd(string command) => RunRaw("cmd.exe", $"/c \"{command}\"");

    private static ProcessStartInfo Start(string exe, Encoding? encoding, bool redirectInput, string? workingDirectory) => new(exe)
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        RedirectStandardError = true,
        RedirectStandardInput = redirectInput,
        CreateNoWindow = true,
        StandardOutputEncoding = encoding ?? OemEncoding(),
        StandardErrorEncoding = encoding ?? OemEncoding(),
        WorkingDirectory = workingDirectory ?? "",
    };

    private static Result Wait(ProcessStartInfo info, string? input)
    {
        var output = new StringBuilder();
        using var process = new Process { StartInfo = info };
        void Collect(object _, DataReceivedEventArgs e)
        {
            if (e.Data is not null)
            {
                lock (output)
                {
                    output.Append(e.Data).Append('\n');
                }
            }
        }

        process.OutputDataReceived += Collect;
        process.ErrorDataReceived += Collect;
        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        if (input is not null)
        {
            process.StandardInput.Write(input);
            process.StandardInput.Close();
        }

        process.WaitForExit();
        lock (output)
        {
            return new Result(process.ExitCode, output.ToString().Replace("\0", "", StringComparison.Ordinal));
        }
    }

    /// <summary>Runs a tool and throws unless it exits with 0 (Invoke-Tool of the PowerShell builders). Returns the trimmed output.</summary>
    public static string Check(string exe, params string[] arguments)
    {
        var result = Run(exe, arguments);
        if (result.ExitCode != 0)
        {
            throw new IOException($"{exe} {string.Join(' ', arguments)} failed ({result.ExitCode}): {result.Output.Trim()}");
        }

        return result.Output.Trim();
    }
}
