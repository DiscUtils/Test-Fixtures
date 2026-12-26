# Runs buildcheck.py in WSL without a window; the arguments are buildcheck.py's. Paths may be Windows paths.
$self = Join-Path $PSScriptRoot 'buildcheck.py'
function ConvertTo-WslPath([string]$p) {
    if ($p -match '^([A-Za-z]):[\\/](.*)$') { '/mnt/' + $Matches[1].ToLower() + '/' + $Matches[2].Replace('\', '/') } else { $p }
}
$psi = [System.Diagnostics.ProcessStartInfo]::new('wsl.exe')
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
$all = @('-d', 'Ubuntu', '-u', 'root', '--', 'nice', '-n', '19', 'python3', '-I', '-B', $self) + $args
$psi.Arguments = ($all | ForEach-Object {      # one string: ArgumentList is not in PowerShell 5.1, and wsl.exe wants its own options unquoted
    $a = ConvertTo-WslPath ($_ -join ',')
    if ($a -match '\s') { "`"$a`"" } else { $a }
}) -join ' '
$p = [System.Diagnostics.Process]::Start($psi)
$p.StandardInput.Close()
$err = $p.StandardError.ReadToEndAsync()
$p.StandardOutput.ReadToEnd().TrimEnd()
$p.WaitForExit()
if ($err.Result) { $err.Result.TrimEnd() }
exit $p.ExitCode
