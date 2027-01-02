# The build logger of a fixture for Windows hosts and VMs (fixture.md section 5). Same commands and the same JSON entry shapes as
# fixture-log.py, so `merge` works across the two. Runs on plain Windows PowerShell 5.1; standalone (copy this one file to a VM).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File fixture-log.ps1 [--record FILE] [--on ROLE] run [--case ID]... [--shell SHELL] -- COMMAND [ARGS...]
#   ... start [--case ID]... [--name N] [--output FILE] -- COMMAND [ARGS...]   (a process that runs across other entries)
#   ... stop [--name N] [--kill] [--timeout S]
#   ... note [--case ID]... "TEXT"  (free text: a manual or GUI action, or a step the commands do not show)
#   ... merge OTHER.build.json...   (log entries brought in, sorted by timestamp, duplicates dropped)
#
# The record is --record FILE, else the environment variable FIXTURE_LOG; a missing record is created as
# {"$schema": "<the build record schema>", "log": []}. Times are UTC ISO 8601 with milliseconds and Z. Every entry says `on` which
# machine role ran it, never a machine name: --on ROLE, else $env:FIXTURE_LOG_ON, else windows-host (a Hyper-V guest's logger runs
# with --on hyperv-vm). `run --shell powershell` marks a cmdlet (New-VHD) logged with its parameters as argv. The record is written
# atomically as 2-space-indented UTF-8 JSON without a byte order mark. `run` and `stop` exit with the command's exit code (`run` 127 when it cannot
# be started, `stop --kill` 0); the other commands exit 0, or 2 when they could not do it.
#
# `start` runs the command under a hidden watcher (this script again) that writes its pid, then its exit code and end time, to
# `.<record name>.<name>.proc.json` next to the record; `stop` waits for that (--timeout seconds, default 30; then it ends the
# process and logs "killed": true), logs the stop entry and deletes the file. The name defaults to the command's file name without
# extension. Unlike fixture-log.py, the watcher writes --output once the process has ended, not as it runs.
#
# `--case ID` tags an entry with a case it aims to make: its `cases_introduced`, left out when there is none. No entry holds a path
# of the machine that built the fixture: the build scripts give the real prefixes in FIXTURE_LOG_REPO, FIXTURE_LOG_WORK,
# FIXTURE_LOG_MOUNT and FIXTURE_LOG_TOOLS, and argv and note text are written with the placeholders $REPO, $WORK, $MOUNT and $TOOLS
# (fixture.md "Placeholders"); a program found on PATH (argv[0]) is written by its bare name.

$ErrorActionPreference = 'Stop'
$script:Utf8 = New-Object System.Text.UTF8Encoding($false)
$script:Inv = [System.Globalization.CultureInfo]::InvariantCulture

function Fail([string]$msg) {
    [Console]::Error.WriteLine("error: " + $msg)
    exit 2
}

function Now-Utc {
    return [DateTime]::UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $script:Inv)
}

function Quote-Json([string]$s) {
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    foreach ($ch in $s.ToCharArray()) {
        $c = [int]$ch
        if ($ch -eq '"') { [void]$sb.Append('\"') }
        elseif ($ch -eq '\') { [void]$sb.Append('\\') }
        elseif ($c -eq 10) { [void]$sb.Append('\n') }
        elseif ($c -eq 13) { [void]$sb.Append('\r') }
        elseif ($c -eq 9) { [void]$sb.Append('\t') }
        elseif ($c -eq 8) { [void]$sb.Append('\b') }
        elseif ($c -eq 12) { [void]$sb.Append('\f') }
        elseif ($c -lt 32) { [void]$sb.Append(('\u{0:x4}' -f $c)) }
        else { [void]$sb.Append($ch) }
    }
    [void]$sb.Append('"')
    return $sb.ToString()
}

# JSON text like Python's json.dumps(indent=2, ensure_ascii=False); $compact gives sorted keys and no spaces (the merge identity).
function To-Json($v, [int]$level, [bool]$compact) {
    if ($null -eq $v) { return 'null' }
    if ($v -is [bool]) { if ($v) { return 'true' } else { return 'false' } }
    if ($v -is [string]) { return (Quote-Json $v) }
    if ($v -is [DateTime]) { return (Quote-Json ($v.ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $script:Inv))) }
    if ($v -is [int] -or $v -is [long] -or $v -is [int16] -or $v -is [byte] -or $v -is [uint32] -or $v -is [uint64]) {
        return $v.ToString($script:Inv)
    }
    if ($v -is [double] -or $v -is [single] -or $v -is [decimal]) { return $v.ToString('R', $script:Inv) }
    $pad = '  ' * ($level + 1)
    $padEnd = '  ' * $level
    if ($v -is [System.Collections.IDictionary] -or $v -is [System.Management.Automation.PSCustomObject]) {
        $pairs = @()
        if ($v -is [System.Collections.IDictionary]) {
            foreach ($k in $v.Keys) { $pairs += , @([string]$k, $v[$k]) }
        } else {
            foreach ($p in $v.PSObject.Properties) { $pairs += , @([string]$p.Name, $p.Value) }
        }
        if ($pairs.Count -eq 0) { return '{}' }
        if ($compact) { $pairs = @($pairs | Sort-Object { $_[0] } -CaseSensitive) }
        $parts = @()
        foreach ($pr in $pairs) {
            if ($compact) { $parts += ((Quote-Json $pr[0]) + ':' + (To-Json $pr[1] 0 $true)) }
            else { $parts += ($pad + (Quote-Json $pr[0]) + ': ' + (To-Json $pr[1] ($level + 1) $false)) }
        }
        if ($compact) { return '{' + ($parts -join ',') + '}' }
        return "{`n" + ($parts -join ",`n") + "`n" + $padEnd + '}'
    }
    if ($v -is [System.Collections.IEnumerable]) {
        $items = @()
        foreach ($e in $v) { $items += , $e }
        if ($items.Count -eq 0) { return '[]' }
        $parts = @()
        foreach ($e in $items) {
            if ($compact) { $parts += (To-Json $e 0 $true) }
            else { $parts += ($pad + (To-Json $e ($level + 1) $false)) }
        }
        if ($compact) { return '[' + ($parts -join ',') + ']' }
        return "[`n" + ($parts -join ",`n") + "`n" + $padEnd + ']'
    }
    return (Quote-Json ([string]$v))
}

function Load-Record([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) {
        $r = New-Object PSObject
        $r | Add-Member -NotePropertyName '$schema' -NotePropertyValue '../../schemas/fixture-build-5.schema.json'
        $r | Add-Member -NotePropertyName log -NotePropertyValue (New-Object object[] 0)
        return $r
    }
    try {
        $text = [System.IO.File]::ReadAllText((Resolve-Path -LiteralPath $path).Path, $script:Utf8)
        $r = ConvertFrom-Json -InputObject $text
    } catch {
        Fail ("cannot read record " + $path + ": " + $_.Exception.Message)
    }
    if ($null -eq $r -or $r -isnot [System.Management.Automation.PSCustomObject]) { Fail ("not a build record: " + $path) }
    if ($null -eq $r.PSObject.Properties['log']) { $r | Add-Member -NotePropertyName log -NotePropertyValue (New-Object object[] 0) }
    return $r
}

function Log-Of($rec) {
    $list = New-Object System.Collections.ArrayList
    if ($null -ne $rec.log) { foreach ($e in $rec.log) { [void]$list.Add($e) } }
    return , $list
}

function Save-Record([string]$path, $rec) {
    $full = [System.IO.Path]::GetFullPath($path)
    $tmp = $full + '.tmp'
    [System.IO.File]::WriteAllText($tmp, ((To-Json $rec 0 $false) + "`n"), $script:Utf8)
    for ($i = 0; $i -lt 50; $i++) {
        try {
            if (Test-Path -LiteralPath $full) { [System.IO.File]::Delete($full) }
            [System.IO.File]::Move($tmp, $full)
            return
        } catch {
            Start-Sleep -Milliseconds 100
        }
    }
    Fail ("cannot replace " + $full + ": still open in another process")
}

function Append-Entry([string]$path, $entry) {
    $rec = Load-Record $path
    $list = Log-Of $rec
    [void]$list.Add($entry)
    $rec.log = $list.ToArray()
    Save-Record $path $rec
}

function Check-Cases($cases) {
    foreach ($c in $cases) {
        if ($c -cnotmatch '^[A-Z0-9]+(-[A-Z0-9]+)*-[0-9]{3,}$') { Fail ("not a case ID: " + $c) }
    }
}

# The placeholders the environment sets ($REPO ... from FIXTURE_LOG_REPO ...), the longest value first (fixturelib.PLACEHOLDERS).
function Placeholder-Values {
    $out = @()
    foreach ($n in @('REPO', 'WORK', 'MOUNT', 'TOOLS')) {
        $v = [Environment]::GetEnvironmentVariable('FIXTURE_LOG_' + $n)
        if ($v) { $v = $v.TrimEnd('/', '\'); if ($v) { $out += , @($n, $v) } }
    }
    return , @($out | Sort-Object -Property @{ Expression = { $_[1].Length }; Descending = $true })
}

# `text` with each placeholder's value, where a path starts with it, written as $NAME.
function To-Placeholders([string]$text) {
    foreach ($p in (Placeholder-Values)) {
        if ($null -eq $p) { continue }
        $text = [regex]::Replace($text, [regex]::Escape($p[1]) + '(?=[/\\]|$|[^\w.-])', ('$' + $p[0]).Replace('$', '$$'),
                                 [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    }
    return $text
}

# argv as the log records it: argv[0] by its bare name when PATH finds it there, every path prefix as its placeholder.
function Logged-Argv($argv) {
    $out = @()
    for ($i = 0; $i -lt $argv.Count; $i++) {
        $a = [string]$argv[$i]
        if ($i -eq 0 -and [System.IO.Path]::IsPathRooted($a)) {
            $found = Get-Command ([System.IO.Path]::GetFileName($a)) -CommandType Application -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($found -and ([System.IO.Path]::GetFullPath($found.Source) -eq [System.IO.Path]::GetFullPath($a))) {
                $a = [System.IO.Path]::GetFileName($a)
            }
        }
        $out += (To-Placeholders $a)
    }
    return , [object[]]$out
}

# The entry with `cases_introduced` when it introduces any.
function Tagged($entry, $cases) {
    if ($cases.Count -gt 0) { $entry['cases_introduced'] = [object[]]$cases }
    return $entry
}

function Time-Key($s) {
    try {
        $dto = [DateTimeOffset]::Parse([string]$s, $script:Inv, [System.Globalization.DateTimeStyles]::AssumeUniversal)
        return $dto.UtcTicks
    } catch {
        return [long]0
    }
}

# One argument of a Windows command line, quoted by the rules CommandLineToArgvW reads back.
function Quote-Arg([string]$a) {
    if ($a.Length -gt 0 -and $a -notmatch '[\s"]') { return $a }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    $bs = 0
    foreach ($ch in $a.ToCharArray()) {
        if ($ch -eq '\') { $bs++ }
        elseif ($ch -eq '"') { [void]$sb.Append(('\' * (2 * $bs + 1)) + '"'); $bs = 0 }
        else { [void]$sb.Append(('\' * $bs) + $ch); $bs = 0 }
    }
    [void]$sb.Append(('\' * (2 * $bs)) + '"')
    return $sb.ToString()
}

function Proc-File([string]$rec, [string]$name) {
    $full = [System.IO.Path]::GetFullPath($rec)
    return (Join-Path (Split-Path -Parent $full) ('.' + (Split-Path -Leaf $full) + '.' + $name + '.proc.json'))
}

function Read-Proc([string]$path) {
    try { return (ConvertFrom-Json -InputObject ([System.IO.File]::ReadAllText($path, $script:Utf8))) } catch { return $null }
}

function Write-Proc([string]$path, $data) {
    for ($k = 0; $k -lt 50; $k++) {
        try { [System.IO.File]::WriteAllText($path, (To-Json $data 0 $true), $script:Utf8); return } catch { Start-Sleep -Milliseconds 50 }
    }
}

function Has-Key($o, [string]$k) { return ($null -ne $o -and $null -ne $o.PSObject.Properties[$k]) }

# ---- arguments (no param block: the command's own arguments must pass through untouched) ----
$record = $env:FIXTURE_LOG
$on = $env:FIXTURE_LOG_ON
if (-not $on) { $on = 'windows-host' }
$shell = $null
$cases = @()
$positional = @()
$command = @()
$verb = $null
$name = $null
$output = $null
$state = $null
$kill = $false
$timeout = 30.0
$i = 0
$n = $args.Count
while ($i -lt $n) {
    $a = [string]$args[$i]
    if ($a -ceq '--record') {
        if ($i + 1 -ge $n) { Fail '--record needs a file' }
        $record = [string]$args[$i + 1]
        $i += 2
    } elseif ($a -ceq '--on') {
        if ($i + 1 -ge $n) { Fail '--on needs a role' }
        $on = [string]$args[$i + 1]
        $i += 2
    } elseif ($null -eq $verb) {
        $verb = $a
        $i++
    } elseif ($a -ceq '--') {
        if (@('run', 'start', '_watch') -notcontains $verb) { Fail '`--` only goes with run and start' }
        for ($j = $i + 1; $j -lt $n; $j++) { $command += [string]$args[$j] }
        $i = $n
    } elseif ($a -ceq '--case') {
        if ($i + 1 -ge $n) { Fail '--case needs an ID' }
        $cases += [string]$args[$i + 1]
        $i += 2
    } elseif (@('--name', '--output', '--state', '--timeout', '--shell') -ccontains $a) {
        if ($i + 1 -ge $n) { Fail ($a + ' needs a value') }
        $v = [string]$args[$i + 1]
        if ($a -ceq '--name') { $name = $v } elseif ($a -ceq '--output') { $output = $v } elseif ($a -ceq '--shell') { $shell = $v }
        elseif ($a -ceq '--state') { $state = $v } else { $timeout = [double]::Parse($v, $script:Inv) }
        $i += 2
    } elseif ($a -ceq '--kill') {
        $kill = $true
        $i++
    } else {
        $positional += $a
        $i++
    }
}

if ($null -eq $verb) { Fail 'give a command: run, start, stop, note or merge' }
if (-not $record) { Fail 'no record: give --record FILE or set FIXTURE_LOG' }
if ($on -cnotmatch '^[a-z][a-z0-9-]*$' -or ($null -ne $shell -and $shell -cnotmatch '^[a-z][a-z0-9-]*$')) {
    Fail ("--on and --shell take a lowercase role word, got '" + $on + "' '" + $shell + "'")
}

if ($verb -eq 'run') {
    if ($command.Count -eq 0) { Fail 'run needs a command after --' }
    Check-Cases $cases
    $t = Now-Utc
    $global:LASTEXITCODE = 0
    $rc = 0
    $exe = $command[0]
    $rest = @()
    if ($command.Count -gt 1) { $rest = $command[1..($command.Count - 1)] }
    $ErrorActionPreference = 'Continue'
    try {
        & $exe @rest
        $rc = $global:LASTEXITCODE
        if ($null -eq $rc) { $rc = 0 }
        if (-not $?) { if ($rc -eq 0) { $rc = 1 } }
    } catch {
        [Console]::Error.WriteLine("fixture-log: cannot start '" + $exe + "': " + $_.Exception.Message)
        $rc = 127
    }
    $ErrorActionPreference = 'Stop'
    $end = Now-Utc
    $entry = [ordered]@{ timestamp = $t; on = $on; kind = 'run' }
    if ($shell) { $entry['shell'] = $shell }
    $entry['argv'] = (Logged-Argv $command); $entry['exit'] = [int]$rc; $entry['ended'] = $end
    Append-Entry $record (Tagged $entry $cases)
    exit $rc
}
elseif ($verb -eq '_watch') {
    # the hidden watcher of `start`: runs the command, records its pid, then its exit code and end time
    # no state file: `start` gave up waiting and reported a failure; a command run now would be in no log
    if (-not (Test-Path -LiteralPath $state)) { exit 1 }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $command[0]
    $rest = @()
    if ($command.Count -gt 1) { $rest = $command[1..($command.Count - 1)] }
    $psi.Arguments = (($rest | ForEach-Object { Quote-Arg ([string]$_) }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    if ($output) { $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true }
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
    } catch {
        Write-Proc $state ([ordered]@{ pid = $null; exit = 127; end = (Now-Utc); error = $_.Exception.Message })
        exit 127
    }
    if (-not (Test-Path -LiteralPath $state)) { try { $p.Kill() } catch { }; exit 1 }
    Write-Proc $state ([ordered]@{ pid = $p.Id })
    $outTask = $null; $errTask = $null
    if ($output) { $outTask = $p.StandardOutput.ReadToEndAsync(); $errTask = $p.StandardError.ReadToEndAsync() }
    $p.WaitForExit()
    $end = Now-Utc
    if ($output) { [System.IO.File]::AppendAllText($output, ($outTask.Result + $errTask.Result), $script:Utf8) }
    Write-Proc $state ([ordered]@{ pid = $p.Id; exit = [int]$p.ExitCode; end = $end })
    exit 0
}
elseif ($verb -eq 'start') {
    if ($command.Count -eq 0) { Fail 'start needs a command after --' }
    Check-Cases $cases
    if (-not $name) { $name = [System.IO.Path]::GetFileNameWithoutExtension($command[0]) }
    if ($name -cnotmatch '^[A-Za-z0-9_.-]+$') { Fail ("not a usable name: " + $name + " (give --name)") }
    $st = Proc-File $record $name
    if (Test-Path -LiteralPath $st) { Fail ("'" + $name + "' is already started (" + (Split-Path -Leaf $st) + "); stop it first") }
    Write-Proc $st ([ordered]@{})
    $t = Now-Utc
    $wargs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath, '--record', [System.IO.Path]::GetFullPath($record),
               '_watch', '--state', $st)
    if ($output) { $wargs += @('--output', [System.IO.Path]::GetFullPath($output)) }
    $wargs += '--'
    $wargs += $command
    $line = (($wargs | ForEach-Object { Quote-Arg ([string]$_) }) -join ' ')
    # ShellExecute: the watcher inherits no handle of this process, so a caller reading this script's output is not kept waiting
    Start-Process -FilePath (Get-Process -Id $PID).Path -ArgumentList $line -WindowStyle Hidden | Out-Null
    $info = $null
    $deadline = [DateTime]::UtcNow.AddSeconds(120)   # on a host at full load the watcher alone can take over 10
    while ([DateTime]::UtcNow -lt $deadline) {
        $info = Read-Proc $st
        if (Has-Key $info 'pid') { break }
        Start-Sleep -Milliseconds 50
    }
    if (-not (Has-Key $info 'pid')) { Remove-Item -LiteralPath $st -Force; Fail ("the watcher of '" + $name + "' did not start") }
    if ($null -eq $info.pid) {
        Remove-Item -LiteralPath $st -Force
        $entry = [ordered]@{ timestamp = $t; on = $on; kind = 'run'; argv = (Logged-Argv $command); exit = 127; ended = [string]$info.end }
        Append-Entry $record (Tagged $entry $cases)
        Write-Output ("fixture-log: cannot start '" + $command[0] + "': " + $info.error)
        exit 127
    }
    $entry = [ordered]@{ timestamp = $t; on = $on; kind = 'start'; name = $name; argv = (Logged-Argv $command); pid = [int]$info.pid }
    Append-Entry $record (Tagged $entry $cases)
    Write-Output ("fixture-log: started " + $name + " (pid " + $info.pid + "), logged in " + $record)
    exit 0
}
elseif ($verb -eq 'stop') {
    $names = @()
    if ($name) { $names = @($name) } else {
        $full = [System.IO.Path]::GetFullPath($record)
        $prefix = '.' + (Split-Path -Leaf $full) + '.'
        foreach ($f in (Get-ChildItem -LiteralPath (Split-Path -Parent $full) -Force -File | Where-Object { $_.Name.StartsWith($prefix) -and $_.Name.EndsWith('.proc.json') })) {
            $names += $f.Name.Substring($prefix.Length, $f.Name.Length - $prefix.Length - '.proc.json'.Length)
        }
    }
    if ($names.Count -eq 0) { Fail 'no started process to stop' }
    if ($names.Count -gt 1) { Fail ("several started (" + (($names | Sort-Object) -join ', ') + "): give --name") }
    $name = $names[0]
    $st = Proc-File $record $name
    $info = Read-Proc $st
    if (-not (Has-Key $info 'pid')) { Fail ("'" + $name + "' was not started") }
    $t = Now-Utc
    $killed = $false
    if ($kill -and -not (Has-Key $info 'exit')) {
        try { Stop-Process -Id ([int]$info.pid) -Force -ErrorAction Stop } catch { }
        $killed = $true
    }
    $deadline = [DateTime]::UtcNow.AddSeconds($timeout)
    while (-not (Has-Key $info 'exit') -and [DateTime]::UtcNow -lt $deadline) {
        Start-Sleep -Milliseconds 100
        $r = Read-Proc $st
        if ($null -ne $r) { $info = $r }
    }
    if (-not (Has-Key $info 'exit')) {
        try { Stop-Process -Id ([int]$info.pid) -Force -ErrorAction Stop } catch { }
        $killed = $true
        $deadline = [DateTime]::UtcNow.AddSeconds(10)
        while (-not (Has-Key $info 'exit') -and [DateTime]::UtcNow -lt $deadline) {
            Start-Sleep -Milliseconds 100
            $r = Read-Proc $st
            if ($null -ne $r) { $info = $r }
        }
    }
    $rc = -1
    if (Has-Key $info 'exit') { $rc = [int]$info.exit }
    $end = Now-Utc
    if (Has-Key $info 'end') { $end = [string]$info.end }
    $entry = [ordered]@{ timestamp = $t; on = $on; kind = 'stop'; name = $name; exit = $rc; ended = $end }
    if ($killed) { $entry['killed'] = $true }
    Append-Entry $record $entry
    Remove-Item -LiteralPath $st -Force -ErrorAction SilentlyContinue
    $k = ''
    if ($killed) { $k = ' (killed)' }
    Write-Output ("fixture-log: stopped " + $name + ": exit " + $rc + $k + ", logged in " + $record)
    if ($kill) { exit 0 }
    if ($rc -ge 0 -and $rc -lt 256) { exit $rc }
    exit 1
}
elseif ($verb -eq 'note') {
    Check-Cases $cases
    if ($positional.Count -ne 1 -or $positional[0].Trim().Length -eq 0) { Fail 'note takes one text' }
    $entry = [ordered]@{ timestamp = (Now-Utc); on = $on; kind = 'note'; text = (To-Placeholders $positional[0]) }
    Append-Entry $record (Tagged $entry $cases)
    Write-Output ("fixture-log: note logged in " + $record)
    exit 0
}
elseif ($verb -eq 'merge') {
    if ($positional.Count -eq 0) { Fail 'merge needs the other records' }
    $rec = Load-Record $record
    $entries = New-Object System.Collections.ArrayList
    foreach ($e in (Log-Of $rec)) { [void]$entries.Add($e) }
    $before = $entries.Count
    foreach ($other in $positional) {
        if (-not (Test-Path -LiteralPath $other)) { Fail ("not found: " + $other) }
        $o = Load-Record $other
        foreach ($e in (Log-Of $o)) { [void]$entries.Add($e) }
    }
    $seen = @{}
    $uniq = New-Object System.Collections.ArrayList
    foreach ($e in $entries) {
        $k = To-Json $e 0 $true
        if (-not $seen.ContainsKey($k)) { $seen[$k] = $true; [void]$uniq.Add($e) }
    }
    $rows = @()
    for ($x = 0; $x -lt $uniq.Count; $x++) { $rows += , @((Time-Key $uniq[$x].timestamp), $x) }
    $sorted = @($rows | Sort-Object @{ Expression = { $_[0] } }, @{ Expression = { $_[1] } })
    $out = New-Object System.Collections.ArrayList
    foreach ($r in $sorted) { [void]$out.Add($uniq[$r[1]]) }
    $rec.log = $out.ToArray()
    Save-Record $record $rec
    Write-Output ("fixture-log: merged " + $positional.Count + " record(s) into " + $record + ": " + $out.Count + " entries (" +
        ($entries.Count - $uniq.Count) + " duplicate(s) dropped, " + ($uniq.Count - $before) + " new)")
    exit 0
}
else {
    Fail ("unknown command " + $verb + " (run, start, stop, note, merge)")
}
