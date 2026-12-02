#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding(DefaultParameterSetName='New')]
param(
    [Parameter(Mandatory,ParameterSetName='New')][string]$OutputDirectory,
    [Parameter(Mandatory,ParameterSetName='New')]
    [ValidateSet('format','control','root','security','seed','seed-control','ordinary','pressure','pressure-control','pressure-overwrite')][string]$Workload,
    [Parameter(ParameterSetName='New')][string]$SourceObservation,
    [Parameter(ParameterSetName='New')][string]$BlankVhdx,
    [Parameter(ParameterSetName='New')][switch]$PrepareExternal,
    [Parameter(ParameterSetName='New')][ValidateRange(1MB,1099511627776)][long]$Capacity = 1GB,
    [Parameter(ParameterSetName='New')][ValidateSet(512,4096)][int]$LogicalSectorSize = 512,
    [Parameter(ParameterSetName='New')][ValidateSet(512,4096)][int]$PhysicalSectorSize = 4096,
    [Parameter(ParameterSetName='New')][ValidateSet(4096,8192,16384,32768,65536)][int]$ClusterSize = 65536,
    [Parameter(ParameterSetName='New')][ValidateRange(0,65536)][int]$InitializedSlots = 0,
    [Parameter(ParameterSetName='New')][ValidateRange(1,8192)][int]$SecurityCount = 512,
    [Parameter(ParameterSetName='New')][hashtable]$PressureLimits,
    [Parameter(Mandatory,ParameterSetName='Seal')][string]$SealJob
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3

function Write-NewJson($Path, $Value) {
    $data = [Text.Encoding]::UTF8.GetBytes(($Value | ConvertTo-Json -Depth 14))
    $s = [IO.File]::Open($Path, 'CreateNew', 'Write', 'None')
    try { $s.Write($data, 0, $data.Length) } finally { $s.Dispose() }
}
function Read-Json($Path) { Get-Content -Raw -LiteralPath $Path | ConvertFrom-Json }
function Get-DetachedImage([string]$Path, $Req) {
    $v = Get-VHD -Path $Path
    if ($v.VhdFormat -ne 'VHDX' -or $v.VhdType -ne 'Dynamic' -or $v.ParentPath -or $v.Attached -or
        $v.Size -ne $Req.capacity -or $v.LogicalSectorSize -ne $Req.logical -or $v.PhysicalSectorSize -ne $Req.physical) {
        throw "Expected a detached standalone dynamic VHDX of the requested geometry: $Path"
    }
    $v
}
function Complete-Observation([string]$Path) {
    $file = Get-Item -LiteralPath $Path
    $j = Read-Json $file.FullName
    if ($j.id -notmatch '^[a-f0-9]{32}$' -or $file.Name -ne "$($j.id).job.json") { throw 'Invalid job name or ID.' }
    $dir = $file.DirectoryName
    $result = Read-Json (Join-Path $dir "$($j.id).result.json")
    if ($result.id -ne $j.id -or $result.stage -ne $j.stage -or $result.status -ne 'success' -or
        -not $result.cleanDismount -or $result.windows.BuildNumber -notmatch '^\d+$') { throw 'Incomplete guest checkpoint.' }
    $req = $j.requested
    $sector = switch ("$($req.logical)/$($req.physical)") {
        '512/4096' { '512e' } '512/512' { '512n' } '4096/4096' { '4kn' } default { throw 'Unsupported sector geometry.' }
    }
    $stage = @{format='00-format';control='01-control';root='10-root';security='20-security';seed='30-seed'
        'seed-control'='31-seed-control';ordinary='32-ordinary';pressure='40-pressure'
        'pressure-control'='41-pressure-control';'pressure-overwrite'='42-pressure-overwrite'}[$j.stage]
    if (-not $stage) { throw 'Unknown observation stage.' }
    $stem = "win-build$($result.windows.BuildNumber)-$sector-$($req.cluster / 1KB)k-$stage-$($j.id)"
    $image = Join-Path $dir "$stem.vhdx"
    $sidecar = Join-Path $dir "$stem.mirror.json"
    $work = Join-Path $dir "$($j.id).work.vhdx"
    if (Test-Path -LiteralPath $sidecar) { throw "Observation already sealed: $sidecar" }
    # A seal interrupted after the rename may finish without replacing the image.
    if (Test-Path -LiteralPath $work) {
        [void](Get-DetachedImage $work $req)
        [IO.File]::Move($work, $image)
    }
    $vhd = Get-DetachedImage $image $req
    (Get-Item -LiteralPath $image).IsReadOnly = $true
    $info = [ordered]@{ observationId=$stem; sourceObservationId=$j.sourceObservationId; sourceSha256=$j.sourceSha256
        image="$stem.vhdx"; imageLength=(Get-Item -LiteralPath $image).Length
        imageSha256=(Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash
        requested=$req; container=($vhd | Select-Object VhdType,VhdFormat,Size,LogicalSectorSize,PhysicalSectorSize,DiskIdentifier)
        initializedSlotsInput=$j.initializedSlots; guest=$result }
    $pending = Join-Path $dir "$([guid]::NewGuid().ToString('N')).pending.json"
    Write-NewJson $pending $info
    [IO.File]::Move($pending, $sidecar)
    $sidecar
}

if ($PSCmdlet.ParameterSetName -eq 'Seal') { Complete-Observation $SealJob; return }
if ($LogicalSectorSize -gt $PhysicalSectorSize) { throw 'Invalid requested sector geometry.' }
if (($Workload -eq 'format') -eq [bool]$SourceObservation -or ($BlankVhdx -and $Workload -ne 'format')) {
    throw 'Format requires a new disk or detached blank VHDX. Every child requires a source sidecar.'
}
$dir = (New-Item -Path $OutputDirectory -ItemType Directory -Force).FullName
$id = [guid]::NewGuid().ToString('N')
$work = Join-Path $dir "$id.work.vhdx"
$path = Join-Path $dir "$id.job.json"
$req = [ordered]@{ capacity=$Capacity; logical=$LogicalSectorSize; physical=$PhysicalSectorSize; cluster=$ClusterSize }
$job = [ordered]@{ id=$id; stage=$Workload; requested=$req; sourceObservationId=$null; sourceSha256=$null
    partitionGuid=$null; volumeSerial=$null; sourceTarget=$null; initializedSlots=$InitializedSlots; securityCount=$SecurityCount }
if ($Workload -like 'pressure*') {
    if (-not $PressureLimits -or $PrepareExternal) { throw 'Use the bounded Start-F19Pressure entry point.' }
    $job.pressureLimits = $PressureLimits
}
if ($SourceObservation) {
    $parentFile = Get-Item -LiteralPath $SourceObservation
    $parent = Read-Json $parentFile.FullName
    $expected = if ($Workload -in @('ordinary','seed-control')) { 'seed' } elseif ($Workload -like 'pressure-*') { 'pressure' } else { 'format' }
    if ($parent.guest.stage -ne $expected -or $parent.guest.status -ne 'success' -or -not $parent.guest.cleanDismount -or
        $parentFile.Name -ne "$($parent.observationId).mirror.json" -or $parent.image -ne "$($parent.observationId).vhdx" -or
        [IO.Path]::GetFileName($parent.image) -ne $parent.image) { throw "Expected a sealed $expected observation." }
    foreach ($k in $req.Keys) {
        if ($req[$k] -ne $parent.requested.$k) { throw "Parent has a different requested $k." }
    }
    if ($Workload -eq 'pressure' -and $parent.imageSha256 -ne '95FA6B114622B18E3122E1A2ED98E308BF265661B45E11439D7FBDB0D19CCE39') {
        throw 'Expected the reviewed format image.'
    }
    $source = Join-Path $parentFile.DirectoryName $parent.image
    $job.sourceObservationId = $parent.observationId
    $job.sourceSha256 = $parent.imageSha256
    $job.partitionGuid = $parent.guest.partitionGuid
    $job.volumeSerial = $parent.guest.volumeSerial
    $job.sourceTarget = $parent.guest.target
    if ($expected -eq 'seed') { $job.initializedSlots = $parent.initializedSlotsInput }
    if ($Workload -eq 'seed' -and $job.initializedSlots -le 24) { throw 'Supply the measured initialized mirror slot count (>24).' }
} elseif ($BlankVhdx) {
    $source = (Get-Item -LiteralPath $BlankVhdx).FullName
} else {
    $source = $null
}

if ($source) {
    [void](Get-DetachedImage $source $req)
    [IO.File]::Copy($source, $work, $false)
    (Get-Item -LiteralPath $work).IsReadOnly = $false
    if ($SourceObservation -and (Get-FileHash -LiteralPath $work -Algorithm SHA256).Hash -ne $job.sourceSha256) {
        throw 'Copied bytes do not match the sealed source SHA-256.'
    }
} else {
    New-VHD -Path $work -Dynamic -SizeBytes $Capacity -LogicalSectorSizeBytes $LogicalSectorSize -PhysicalSectorSizeBytes $PhysicalSectorSize | Out-Null
}
[void](Get-DetachedImage $work $req)
Write-NewJson $path $job
if ($PrepareExternal) { $path; return }
$mounted = Mount-VHD -Path $work -NoDriveLetter -Passthru
try {
    $disks = @($mounted | Get-Disk)
    if ($disks.Count -ne 1 -or [string]::IsNullOrWhiteSpace($disks[0].UniqueId) -or
        $disks[0].Number -ne (Get-VHD -Path $work).DiskNumber) { throw 'Cannot map this work VHDX to exactly one disk.' }
    & (Join-Path $PSScriptRoot 'Invoke-NtfsDiskStage.ps1') -JobPath $path -DiskNumber $disks[0].Number -ExpectedUniqueId $disks[0].UniqueId
} finally {
    Dismount-VHD -Path $work
}
Complete-Observation $path
