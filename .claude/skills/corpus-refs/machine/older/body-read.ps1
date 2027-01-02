# In a machine of Windows Server 2016, 2019 or 2022: lists the volume in disk.vhdx, attached read-only (mode ro) or under a throwaway child (mode child), with the lister that Server 2025
# uses. T0, where given, takes the child's disk as this Windows left it. The answer is information: Server 2025 is the reference reader.
$j = 'C:\corpus\job'; $ref = "$j\refsref.exe"; $slug = (Get-Content $j\slug.txt).Trim(); $mode = (Get-Content $j\mode.txt).Trim(); $p = "$j\disk.vhdx"; $a = $p
$k = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'; "build $($k.CurrentBuild).$($k.UBR)"
$l = Get-CimInstance SoftwareLicensingProduct -Filter 'PartialProductKey IS NOT NULL' | Select-Object -First 1; "evaluation: status $($l.LicenseStatus), $([int]($l.GracePeriodRemaining / 1440)) days left"
function Get-Boot($n) { $h = [IO.File]::Open("\\.\PhysicalDrive$n", 'Open', 'Read', 'ReadWrite'); try { $b = New-Object byte[] 4096; $h.Position = 1MB; $null = $h.Read($b, 0, 4096); "$($b[0x28]).$($b[0x29])" } finally { $h.Dispose() } }
$before = (Get-FileHash $p).Hash
if ($mode -eq 'ro') { $n = [int](& $ref attach $p ro) } else { $a = "$j\child.vhdx"; & $ref child $a $p; $n = [int](& $ref attach $a) }
if ($LASTEXITCODE) { throw "attach: $LASTEXITCODE" }
try {
    for ($i = 0; $i -lt 20 -and -not (Get-Disk -Number $n -ErrorAction SilentlyContinue); $i++) { Start-Sleep 1 }
    "version before: $(Get-Boot $n)"
    $d = Get-Disk -Number $n; if ($d.IsOffline) { Set-Disk $n -IsOffline $false }; if ($mode -eq 'child' -and (Get-Disk -Number $n).IsReadOnly) { Set-Disk $n -IsReadOnly $false }; Start-Sleep 3
    "disk read-only: $((Get-Disk -Number $n).IsReadOnly)"
    $v = Get-Partition $n | ForEach-Object AccessPaths | Where-Object { $_ -match 'Volume\{' } | Select-Object -First 1; "volume: $([bool]$v)"
    mountvol T: $v; Start-Sleep 2
    fsutil fsinfo refsinfo T: 2>&1 | ForEach-Object { "refsinfo: $_" } | Select-Object -First 6
    # through \\.\T: and not T:, which opens the current folder and not the volume: the questions about the volume would be refused
    $ErrorActionPreference = 'Continue'; & $ref list '\\.\T:\' $slug C:\corpus\out\view.jsonl 2>&1 | ForEach-Object { "$_" }; "code $LASTEXITCODE"; $ErrorActionPreference = 'Stop'
    Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-ReFS', 'ReFS', 'Microsoft-Windows-ReFS-v1' } -MaxEvents 5 -ErrorAction SilentlyContinue | ForEach-Object { "event $($_.Id): $(($_.Message -split "`r?`n")[0])" }
    if ($mode -eq 'child') {
        try { & $ref close '\\.\T:' } catch { "close: $_" }; "version after: $(Get-Boot $n)"
        $t = (Get-Target T0).Number; $r = [IO.File]::Open("\\.\PhysicalDrive$n", 'Open', 'Read', 'ReadWrite'); $w = [IO.File]::Open("\\.\PhysicalDrive$t", 'Open', 'ReadWrite', 'ReadWrite')
        $size = (Get-Disk -Number $n).Size; $b = New-Object byte[] 1MB; $none = [Convert]::ToBase64String((New-Object byte[] 1MB))
        for ($at = 0L; $at -lt $size; $at += $c) { $r.Position = $at; $c = $r.Read($b, 0, [Math]::Min(1MB, $size - $at)); if (-not $c) { break }; if ([Convert]::ToBase64String($b) -ne $none) { $w.Position = $at; $w.Write($b, 0, $c) } }
        $w.Flush(); $w.Dispose(); $r.Dispose(); "copied $at"
    }
    mountvol T: /D
} finally { & $ref detach $a }
if ((Get-FileHash $p).Hash -ne $before) { throw 'the image changed' }; 'image unchanged'
