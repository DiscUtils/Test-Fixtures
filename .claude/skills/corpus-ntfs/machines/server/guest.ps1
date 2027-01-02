# Loaded first by every script that runs inside the machine (lab.ps1 puts it at C:\corpus\guest.ps1).
if ($env:COMPUTERNAME -ne 'CORPUS2025') { throw 'Only for the corpus machine.' }
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ref = 'C:\corpus\ntfsref.exe'
# a program's error output is text here, not an error of PowerShell; the exit code is in $LASTEXITCODE
function Invoke-Native { $ErrorActionPreference = 'Continue'; $x = $args[0]; $r = @($args | Select-Object -Skip 1); & $x @r 2>&1 | ForEach-Object { "$_" } }
function Invoke-Checked { $x = $args[0]; $r = @($args | Select-Object -Skip 1); Invoke-Native $x @r; if ($LASTEXITCODE) { throw "$x $r : exit code $LASTEXITCODE" } }
function Get-Lun($lun) {
    for ($i = 0; $i -lt 40; $i++) { $d = Get-Disk | Where-Object { $_.Location -match "LUN $lun$" -and $_.BusType -eq 'SAS' }; if ($d) { return $d }; Update-HostStorageCache; Start-Sleep -Milliseconds 250 }
    throw "no disk at LUN $lun"
}
function New-Volume2($lun, $label, [string[]]$options, $letter = 'T') {
    # one MBR partition from 1 MiB to the end, formatted by format.com with the options given
    $d = Get-Lun $lun; Set-Disk $d.Number -IsOffline $false; Set-Disk $d.Number -IsReadOnly $false
    Initialize-Disk $d.Number -PartitionStyle MBR; $p = New-Partition $d.Number -Offset 1MB -UseMaximumSize -MbrType IFS; $p | Set-Partition -NewDriveLetter $letter
    $o = Invoke-Native cmd /c "echo Y| format.com ${letter}: /FS:NTFS /V:$label /Y $options 2>&1"; $e = $LASTEXITCODE; $o | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent' }
    if ($e) { throw "format: exit code $e" }
}
function Open-Volume($number, $letter, [switch]$Write) {
    # the volume of an attached disk; $letter is optional. The machine's policy makes every new disk read-only: -Write takes that away
    $d = Get-Disk $number; if ($Write) { Set-Disk $number -IsReadOnly $false }; if ($d.IsOffline) { Set-Disk $number -IsOffline $false }
    $p = Get-Partition $number | Where-Object { $_.Size -gt 0 } | Select-Object -First 1; if (-not $p) { throw "disk $number has no partition" }
    if ($letter -and $p.DriveLetter -ne $letter) { $p | Set-Partition -NewDriveLetter $letter }
    $v = "\\?\GLOBALROOT\Device\Harddisk$number\Partition$($p.PartitionNumber)"; if (-not $letter) { Invoke-Checked $ref online $v }; $v
}
function Copy-Disk($number, $file) {
    # the raw disk, offline: reading the volume itself would mount it again, and mounting writes
    Set-Disk $number -IsOffline $true; $null = Invoke-Checked $ref copy "\\.\PhysicalDrive$number" $file
}
function New-Scratch($name, [long]$bytes, $sector, $label, [string[]]$options, $letter = 'S', $fs = 'NTFS', [long]$at = 1MB) {
    # a disk of the machine's own, formatted; for trials of format. Returns what format said; $global:made is its exit code
    $f = "C:\corpus\$name.vhdx"; Invoke-Checked $ref create $f $bytes $sector; $n = [int](Invoke-Checked $ref attach $f); $global:number = $n
    Set-Disk $n -IsReadOnly $false; Set-Disk $n -IsOffline $false; Initialize-Disk $n -PartitionStyle MBR
    New-Partition $n -Offset $at -UseMaximumSize -MbrType IFS | Set-Partition -NewDriveLetter $letter
    Invoke-Native cmd /c "echo Y| format.com ${letter}: /FS:$fs /V:$label /Y $options 2>&1" | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent' }; $global:made = $LASTEXITCODE
}
function Save-Scratch($name, $letter = 'S', [switch]$Drop) {
    # closes the volume and leaves the raw disk as C:\corpus\<name>.disk
    if (-not $Drop) { $null = Invoke-Checked $ref close "\\.\${letter}:"; Copy-Disk $global:number "C:\corpus\$name.disk" }
    Invoke-Checked $ref detach "C:\corpus\$name.vhdx"
}
function Close-Volume($letter, $lun) { Invoke-Checked $ref close "\\.\${letter}:"; Set-Disk (Get-Lun $lun).Number -IsOffline $true; 'closed' }
function Read-Disk($name, $mode, $again, $keep) {
    $f = "C:\corpus\$name-$mode.vhdx"; $before = (Get-FileHash $f).Hash; $a = $f; $ro = $null
    if ($mode -eq 'ro') { $n = [int](Invoke-Checked $ref attach $f ro) } else { Set-ItemProperty $f IsReadOnly $true; $a = "C:\corpus\$name-w.vhdx"; Invoke-Checked $ref child $a $f; $n = [int](Invoke-Checked $ref attach $a) }
    try {
        $v = Open-Volume $n -Write:($mode -eq 'child'); "read-only: $((Get-Disk $n).IsReadOnly)"
        Invoke-Native $ref list "$v\" $name "C:\corpus\$name-$mode.jsonl" $again; if ($LASTEXITCODE) { "! the listing failed: $LASTEXITCODE" }
        if ($mode -eq 'child') { Invoke-Native $ref close $v; if ($LASTEXITCODE) { '! the volume was not closed in order' }; if ((Get-Disk $n).Size -lt 1TB) { Copy-Disk $n "C:\corpus\$name-after.disk" } }
    } finally { if (-not $keep) { Invoke-Checked $ref detach $a } }
    if ((Get-FileHash $f).Hash -ne $before) { throw 'the image changed' }; "parent unchanged $($before.ToLower())"
}
