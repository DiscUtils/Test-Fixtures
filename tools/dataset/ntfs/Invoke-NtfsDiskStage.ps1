#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$JobPath,
    [Parameter(Mandatory)][ValidateRange(0,65535)][int]$DiskNumber,
    [Parameter(Mandatory)][ValidateNotNullOrEmpty()][string]$ExpectedUniqueId
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3
. (Join-Path $PSScriptRoot 'Invoke-NtfsTestWorkload.ps1')
if (-not ('F19Volume' -as [type])) { Add-Type -Path (Join-Path $PSScriptRoot 'F19Volume.cs') }
$jobFile = Get-Item -LiteralPath $JobPath
$job = Get-Content -Raw -LiteralPath $jobFile.FullName | ConvertFrom-Json
if ($job.id -notmatch '^[a-f0-9]{32}$' -or $jobFile.Name -ne "$($job.id).job.json" -or
    $job.stage -notin @('format','control','root','security','seed','seed-control','ordinary','pressure','pressure-control','pressure-overwrite')) { throw 'Invalid F19 job.' }
$req = $job.requested
$resultPath = Join-Path $jobFile.DirectoryName "$($job.id).result.json"
$ops = [Collections.Generic.List[object]]::new()
$result = [ordered]@{ id = $job.id; stage = $job.stage; status = 'failed'; cleanDismount = $false
    startedUtc = [datetime]::UtcNow.ToString('o'); operations = $ops; target = $null }

function Invoke-F19Action([string]$Description, [scriptblock]$Action) {
    $entry = [ordered]@{ utc = [datetime]::UtcNow.ToString('o'); operation = $Description; ok = $false }
    $ops.Add($entry)
    & $Action
    $entry.ok = $true
}
function Get-F19Disk {
    if ([string]::IsNullOrWhiteSpace($ExpectedUniqueId)) { throw 'A nonblank independent disk identity is required.' }
    $matchesId = @(Get-Disk | Where-Object { $_.UniqueId -eq $ExpectedUniqueId })
    if ($matchesId.Count -ne 1) { throw 'Expected exactly one disk with the supplied unique ID.' }
    $d = $matchesId[0]
    if ($d.Number -ne $DiskNumber -or $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or
        $d.IsClustered -ne $false -or $d.IsReadOnly -or $d.Size -ne $req.capacity -or
        $d.LogicalSectorSize -ne $req.logical -or $d.PhysicalSectorSize -ne $req.physical) {
        throw 'Disk number, identity, geometry, or disposable-disk safety check failed.'
    }
    $d
}

# Job, evidence and code must live on a different local drive from the specimen.
foreach ($p in @($jobFile.FullName, $PSScriptRoot)) {
    if ($p -notmatch '^([a-zA-Z]):\\' -or (Get-Partition -DriveLetter $Matches[1]).DiskNumber -eq $DiskNumber) {
        throw 'Place the job and scripts on a separate local drive.'
    }
}
$stream = [IO.File]::Open($resultPath, 'CreateNew', 'Write', 'None')
try {
    $os = Get-CimInstance Win32_OperatingSystem
    $result.windows = $os | Select-Object Caption, Version, BuildNumber, OSArchitecture
    $result.ntfsDriver = (Get-Item "$env:SystemRoot\System32\drivers\ntfs.sys").VersionInfo.FileVersion
    $formatter = Get-Item "$env:SystemRoot\System32\untfs.dll" -ErrorAction SilentlyContinue
    $result.formatLibrary = if ($formatter) { $formatter.VersionInfo.FileVersion } else { 'untfs.dll unavailable' }
    $result.windowsUpdateRevision = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name UBR).UBR
    $result.formatProvider = (Get-Command Format-Volume).Module.Version.ToString()
    if ($job.stage -like 'pressure*' -and ($os.ProductType -eq 1 -or $os.Caption -notmatch 'Server 2025' -or
        $os.BuildNumber -ne '26100' -or $result.windowsUpdateRevision -ne 33822 -or
        $result.ntfsDriver -ne '10.0.26100.1 (WinBuild.160101.0800)' -or
        $req.capacity -ne 1GB -or $req.logical -ne 512 -or $req.physical -ne 4096 -or $req.cluster -ne 65536 -or
        $job.partitionGuid -ne '{49fbb73e-f598-4fa5-9c9a-fbc93cc848a3}' -or $job.volumeSerial -ne '0x9C7011B47011965C')) {
        throw 'Pressure experiment build, source identity or geometry mismatch.'
    }
    $disk = Get-F19Disk
    $result.disk = $disk | Select-Object Number, UniqueId, SerialNumber, FriendlyName, BusType, Size, LogicalSectorSize, PhysicalSectorSize
    if ($job.stage -eq 'format' -and ($disk.PartitionStyle -ne 'RAW' -or $disk.NumberOfPartitions -ne 0)) {
        throw 'Formatting requires a blank RAW disk with no partitions.'
    }
    if ($disk.IsOffline) {
        Invoke-F19Action 'Bring verified disk online' { Get-F19Disk | Set-Disk -IsOffline $false }
    }
    $disk = Get-F19Disk
    if ($job.stage -eq 'format') {
        if ($disk.PartitionStyle -ne 'RAW' -or $disk.NumberOfPartitions -ne 0) { throw 'Disk is no longer blank.' }
        Invoke-F19Action 'Initialize verified blank disk GPT' { $disk | Initialize-Disk -PartitionStyle GPT }
        $part = Invoke-F19Action 'Create maximum-size basic data partition and assign a drive letter' {
            New-Partition -DiskNumber (Get-F19Disk).Number -UseMaximumSize -AssignDriveLetter
        }
        if ($part.DiskNumber -ne (Get-F19Disk).Number -or $part.IsBoot -or $part.IsSystem -or
            [guid]$part.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7') { throw 'Unexpected new partition.' }
        Invoke-F19Action "Quick-format new partition NTFS F19TEST cluster=$($req.cluster)" {
            Format-Volume -Partition $part -FileSystem NTFS -NewFileSystemLabel F19TEST -AllocationUnitSize $req.cluster -Confirm:$false | Out-Null
        }
    } else {
        $parts = @(Get-Partition -DiskNumber $disk.Number | Where-Object { $_.Guid -eq $job.partitionGuid })
        if ($parts.Count -ne 1 -or $parts[0].IsBoot -or $parts[0].IsSystem) { throw 'Source partition GUID mismatch.' }
        $part = $parts[0]
        if (-not $part.DriveLetter -or [int][char]$part.DriveLetter -eq 0) {
            Invoke-F19Action 'Assign drive letter to source partition' { $part | Add-PartitionAccessPath -AssignDriveLetter }
        }
    }
    $part = Get-Partition -DiskNumber (Get-F19Disk).Number -PartitionNumber $part.PartitionNumber
    $letter = [string]$part.DriveLetter
    if ($letter -notmatch '^[A-Za-z]$' -or (Get-Partition -DriveLetter $letter).Guid -ne $part.Guid) {
        throw 'Drive letter does not resolve to the verified partition.'
    }
    $vol = $part | Get-Volume
    if ($vol.FileSystem -ne 'NTFS' -or $vol.FileSystemLabel -ne 'F19TEST' -or
        $vol.AllocationUnitSize -ne $req.cluster) { throw 'Unexpected NTFS volume, label or cluster size.' }
    $result.partitionGuid = [string]$part.Guid
    $drive = "$($letter):"
    $root = "$drive\"
    $geo = [F19Volume]::Geometry($drive)
    $result.volumeSerial = '0x{0:X16}' -f [BitConverter]::ToUInt64($geo,0)
    $result.ntfsSectorSize = [BitConverter]::ToUInt32($geo,40)
    $result.clusterSize = [BitConverter]::ToUInt32($geo,44)
    $result.recordSize = [BitConverter]::ToUInt32($geo,48)
    if ($result.ntfsSectorSize -ne $req.logical -or $result.clusterSize -ne $req.cluster -or
        ($job.stage -ne 'format' -and $result.volumeSerial -ne $job.volumeSerial)) { throw 'NTFS identity or geometry mismatch.' }
    $result.ntfsInfo = @(& fsutil.exe fsinfo ntfsinfo $drive)
    if ($LASTEXITCODE -ne 0) { throw 'fsutil fsinfo ntfsinfo failed.' }
    $result.dirtyBefore = [F19Volume]::DirtyFlags($drive)
    if ($job.stage -like 'pressure*') {
        if ($result.recordSize -ne 1024 -or $result.dirtyBefore -ne 0) { throw 'Unexpected FILE size or dirty volume.' }
        . (Join-Path $PSScriptRoot 'Invoke-F19PressureWorkload.ps1')
        Invoke-F19PressureWorkload $job $root $result
    } else {
        Invoke-NtfsTestWorkload $job $root $result
    }
    $result.dirtyBeforeDismount = [F19Volume]::DirtyFlags($drive)
    Invoke-F19Action 'Flush volume cache' { Write-VolumeCache -DriveLetter $letter }
    Invoke-F19Action 'Dismount basic volume and remove its drive letter' {
        if ((Get-Partition -DriveLetter $letter).Guid -ne $part.Guid) { throw 'Drive letter changed.' }
        & mountvol.exe $root /P | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "mountvol /P failed ($LASTEXITCODE)." }
    }
    Invoke-F19Action 'Take the verified disk offline' { Get-F19Disk | Set-Disk -IsOffline $true }
    if (-not (Get-F19Disk).IsOffline) { throw 'Disk is still online.' }
    $result.cleanDismount = $true
    $result.status = 'success'
} catch {
    $result.error = $_.Exception.Message
    throw
} finally {
    $result.finishedUtc = [datetime]::UtcNow.ToString('o')
    $bytes = [Text.Encoding]::UTF8.GetBytes(($result | ConvertTo-Json -Depth 10))
    try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
}
