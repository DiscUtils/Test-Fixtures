#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param([string]$ResultDirectory = (Join-Path $env:USERPROFILE 'F19-acceptance-results'))

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# Use a fresh results directory. A failed trial stays available for inspection.
$folder = (New-Item -ItemType Directory -Path $ResultDirectory).FullName
$work = Join-Path $folder 'working.vhdx'
$result = [ordered]@{ status = 'failed'; startedUtc = [datetime]::UtcNow.ToString('o')
    computer = $env:COMPUTERNAME; os = [Environment]::OSVersion.Version.ToString(); phases = @() }

function Test-ImageHash($path) {
    $file = Get-Item -LiteralPath $path
    if ($file.Length -ne $manifest.imageLength -or
        (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $manifest.imageSha256) {
        throw "Image length or SHA-256 mismatch at $path"
    }
}

function Get-VerifiedDisk([bool]$readOnly) {
    $vhd = Get-VHD -Path $work
    $disks = @(Get-Disk | Where-Object { $_.UniqueId -eq $manifest.diskUniqueId })
    if (!$vhd.Attached -or $disks.Count -ne 1) { throw 'Expected one attached disk with the captured unique ID.' }
    $d = $disks[0]
    if ($d.Number -ne $vhd.DiskNumber -or $d.IsBoot -ne $false -or $d.IsSystem -ne $false -or
        $d.IsClustered -ne $false -or $d.IsReadOnly -ne $readOnly -or $d.Size -ne $manifest.container.Size -or
        $d.LogicalSectorSize -ne $manifest.container.LogicalSectorSize -or
        $d.PhysicalSectorSize -ne $manifest.container.PhysicalSectorSize) { throw 'Disk identity or geometry mismatch.' }
    foreach ($path in @($PSScriptRoot, $folder)) {
        if ($path -notmatch '^([a-zA-Z]):\\' -or (Get-Partition -DriveLetter $Matches[1]).DiskNumber -eq $d.Number) {
            throw 'Keep the code, reference and output on a separate local drive.'
        }
    }
    return $d
}

function Test-Contents($root, $phase, [bool]$readOnly) {
    $expected = $manifest.expected
    $directory = Join-Path $root 'crosscheck'
    $entries = @(Get-ChildItem -LiteralPath $directory -Force)
    if ($entries.Count -ne $expected.files.Count -or
        @(Compare-Object @($expected.files.name) @($entries.Name) -CaseSensitive).Count -ne 0) {
        throw 'Directory membership mismatch.'
    }
    foreach ($file in $expected.files) {
        $path = Join-Path $directory $file.name
        $entry = Get-Item -LiteralPath $path -Force
        if ($entry.PSIsContainer -or $entry.Length -ne $file.length -or
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.sha256) { throw "Payload mismatch at $path" }
    }
    $phase.verifiedFileHashes = $entries.Count
    $phase.rootWriteUtc = [IO.Directory]::GetLastWriteTimeUtc($root).ToString('o')
    if ($readOnly -and [IO.Directory]::GetLastWriteTimeUtc($root).ToFileTimeUtc() -ne [long]$manifest.rootFileTime) {
        throw 'Initial root last-write time mismatch.'
    }
    $sections = [Security.AccessControl.AccessControlSections]'Owner, Group, Access'
    $acl = Get-Acl -LiteralPath (Join-Path $directory 'f140')
    $phase.sddl = $acl.GetSecurityDescriptorSddlForm($sections)
    $wanted = [Security.AccessControl.RawSecurityDescriptor]::new([string]$expected.sddl)
    if ($phase.sddl -cne $wanted.GetSddlForm($sections)) { throw 'f140 owner, group or DACL mismatch.' }
}

function Invoke-AcceptancePhase([bool]$readOnly) {
    $phase = [ordered]@{ readOnly = $readOnly; attached = $false; mountedNTFS = $false; cleanDismount = $false }
    $result.phases += $phase
    Test-ImageHash $work
    $vhd = Get-VHD -Path $work
    if ($vhd.Attached -or $vhd.ParentPath -or $vhd.VhdType -ne 'Dynamic' -or $vhd.VhdFormat -ne 'VHDX' -or
        [guid]$vhd.DiskIdentifier -ne [guid]$manifest.container.DiskIdentifier -or $vhd.Size -ne $manifest.container.Size) {
        throw 'Expected the detached standalone reference geometry and container ID.'
    }
    if (@(Get-Disk | Where-Object { $_.UniqueId -eq $manifest.diskUniqueId }).Count) {
        throw 'Detach other members of this fixture family first.'
    }
    try {
        Mount-VHD -Path $work -NoDriveLetter -ReadOnly:$readOnly
        $phase.attached = $true
        $disk = Get-VerifiedDisk $readOnly
        if ($disk.IsOffline) { $disk | Set-Disk -IsOffline $false }
        $disk = Get-VerifiedDisk $readOnly
        if ($disk.PartitionStyle -ne 'GPT' -or [guid]$disk.Guid -ne [guid]$manifest.expected.diskGuid) { throw 'GPT disk mismatch.' }
        $parts = @(Get-Partition -DiskNumber $disk.Number | Where-Object { $_.Guid -and [guid]$_.Guid -eq [guid]$manifest.expected.partitionGuid })
        if ($parts.Count -ne 1 -or $parts[0].IsBoot -or $parts[0].IsSystem -or
            [guid]$parts[0].GptType -ne [guid]'EBD0A0A2-B9E5-4433-87C0-68B6B72699C7') { throw 'Basic data partition identity mismatch.' }
        if (!$parts[0].DriveLetter -or [int][char]$parts[0].DriveLetter -eq 0) {
            $parts[0] | Add-PartitionAccessPath -AssignDriveLetter
        }
        $part = Get-Partition -DiskNumber $disk.Number -PartitionNumber $parts[0].PartitionNumber
        $letter = [string]$part.DriveLetter
        if ($letter -notmatch '^[A-Za-z]$') { throw 'No drive letter for verified partition.' }
        $byLetter = Get-Partition -DriveLetter $letter
        if ($byLetter.DiskNumber -ne $disk.Number -or $byLetter.Guid -ne $part.Guid) { throw 'Drive letter identity mismatch.' }
        $volume = $part | Get-Volume
        $drive = "$($letter):"
        $root = "$drive\"
        $geo = [F19Volume]::Geometry($drive)
        $phase.volumeSerial = '0x{0:X16}' -f [BitConverter]::ToUInt64($geo,0)
        if ($volume.FileSystem -ne 'NTFS' -or $volume.FileSystemLabel -ne $manifest.expected.label -or
            $volume.AllocationUnitSize -ne $manifest.clusterSize -or $phase.volumeSerial -ne $manifest.volumeSerial -or
            [BitConverter]::ToUInt32($geo,40) -ne $manifest.container.LogicalSectorSize -or
            [BitConverter]::ToUInt32($geo,44) -ne $manifest.clusterSize -or
            [BitConverter]::ToUInt32($geo,48) -ne $manifest.recordSize) { throw 'NTFS volume identity mismatch.' }
        $phase.mountedNTFS = $true
        $phase.dirtyBefore = [F19Volume]::DirtyFlags($drive)
        if ($phase.dirtyBefore -ne 0) { throw 'Windows reports the mounted volume dirty.' }
        Test-Contents $root $phase $readOnly
        if (!$readOnly) {
            $path = Join-Path $root 'crosscheck\native-acceptance.tmp'
            $bytes = [Text.Encoding]::ASCII.GetBytes('F19 Windows write/read/delete')
            $stream = [IO.File]::Open($path, 'CreateNew', 'Write', 'None')
            try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
            if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($path)) -cne [Convert]::ToBase64String($bytes)) {
                throw 'Native write/read mismatch.'
            }
            [IO.File]::Delete($path)
            if (Test-Path -LiteralPath $path) { throw 'Native delete failed.' }
            $phase.nativeWriteReadDelete = $true
            Write-VolumeCache -DriveLetter $letter
        }
        $phase.dirtyBeforeDismount = [F19Volume]::DirtyFlags($drive)
        if ($phase.dirtyBeforeDismount -ne 0) { throw 'Volume dirty before dismount.' }
        $disk = Get-VerifiedDisk $readOnly
        $byLetter = Get-Partition -DriveLetter $letter
        if ($byLetter.DiskNumber -ne $disk.Number -or $byLetter.Guid -ne $part.Guid) { throw 'Drive letter changed.' }
        & mountvol.exe $root /P | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Volume dismount failed ($LASTEXITCODE)." }
        $disk | Set-Disk -IsOffline $true
        if (!(Get-VerifiedDisk $readOnly).IsOffline) { throw 'Disk remained online.' }
        $phase.volumeOffline = $true
    } finally {
        if ((Get-VHD -Path $work).Attached) { Dismount-VHD -Path $work }
    }
    if ((Get-VHD -Path $work).Attached) { throw 'Working copy remained attached.' }
    $phase.cleanDismount = $true
}

try {
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'manifest.json') | ConvertFrom-Json
    if ($manifest.schema -ne 1 -or $manifest.image -cne 'F19-acceptance.vhdx' -or
        $manifest.expected.files.Count -ne 120) { throw 'Unexpected acceptance manifest.' }
    $reference = Join-Path $PSScriptRoot 'F19-acceptance.vhdx'
    Test-ImageHash $reference
    $result.referenceSha256 = $manifest.imageSha256
    $result.discUtilsCommit = $manifest.discUtilsCommit
    foreach ($cmd in 'Get-VHD','Mount-VHD','Dismount-VHD','Get-Disk','Set-Disk','Get-Partition',
              'Add-PartitionAccessPath','Get-Volume','Write-VolumeCache','mountvol.exe') { Get-Command $cmd | Out-Null }
    if ('F19Volume' -as [type]) { throw 'Start a fresh Windows PowerShell process to load the bundled F19Volume helper.' }
    Add-Type -Path (Join-Path $PSScriptRoot 'F19Volume.cs')
    foreach ($pair in @{ Geometry = [byte[]]; DirtyFlags = [uint32] }.GetEnumerator()) {
        $method = [F19Volume].GetMethod($pair.Key, [type[]]@([string]))
        if (!$method -or !$method.IsStatic -or $method.ReturnType -ne $pair.Value) { throw "Incompatible F19Volume.$($pair.Key)" }
    }
    [IO.File]::Copy($reference, $work, $false)
    (Get-Item -LiteralPath $work).IsReadOnly = $false
    Invoke-AcceptancePhase $true
    Invoke-AcceptancePhase $false
    Test-ImageHash $reference
    $result.referenceUnchanged = $true
    $result.status = 'passed'
} catch {
    $result.error = $_.Exception.Message
    throw
} finally {
    $result.finishedUtc = [datetime]::UtcNow.ToString('o')
    $result | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $folder 'result.json')
    $summary = @("F19 native Windows acceptance $($result.status)", "Computer $($result.computer)")
    foreach ($phase in $result.phases) {
        $summary += "ReadOnly=$($phase.readOnly) attached=$($phase.attached) NTFS=$($phase.mountedNTFS) cleanDismount=$($phase.cleanDismount)"
    }
    if ($result.Contains('error')) { $summary += $result.error }
    $summary | Set-Content -Encoding UTF8 (Join-Path $folder 'summary.txt')
    $summary | Out-Host
}
