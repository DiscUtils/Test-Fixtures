#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$Inspector = (Join-Path $PSScriptRoot 'probe\MirrorInspect.dll'),
    [ValidateRange(1,8192)][int]$SecurityCount = 512
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3
$os = Get-CimInstance Win32_OperatingSystem
if ($os.ProductType -eq 1 -or $os.Caption -notmatch 'Server 2025') { throw "Expected Server 2025, found $($os.Caption)." }
$Inspector = (Get-Item -LiteralPath $Inspector).FullName
foreach ($cmd in @('dotnet','New-VHD','Get-VHD','Mount-VHD','Dismount-VHD','Get-Disk','Set-Disk','Initialize-Disk',
        'New-Partition','Format-Volume','Add-PartitionAccessPath','Write-VolumeCache','fsutil.exe','mountvol.exe')) {
    [void](Get-Command $cmd)
}
$runtimes = & dotnet --list-runtimes
if ($LASTEXITCODE -ne 0 -or -not ($runtimes -match '^Microsoft\.NETCore\.App 10\.')) { throw 'MirrorInspect requires the .NET 10 runtime.' }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Select a new output directory for this seven-observation run.' }

$runner = Join-Path $PSScriptRoot 'New-NtfsTestDisks.ps1'
function New-Checkpoint([string]$Stage, [string]$Source, [int]$Slots = 0) {
    $argsForStage = @{ OutputDirectory=$OutputDirectory; Workload=$Stage; SecurityCount=$SecurityCount }
    if ($Source) { $argsForStage.SourceObservation = $Source }
    if ($Slots) { $argsForStage.InitializedSlots = $Slots }
    $receipt = & $runner @argsForStage
    $meta = Get-Content -Raw -LiteralPath $receipt | ConvertFrom-Json
    $image = Join-Path (Split-Path -Parent $receipt) $meta.image
    $lines = & dotnet $Inspector $image
    if ($LASTEXITCODE -ne 0) { throw "Offline inspection failed at $Stage. Preserve the checkpoint." }
    $json = $lines -join [Environment]::NewLine
    $view = $json | ConvertFrom-Json
    $snapshot = [IO.Path]::ChangeExtension($image, '.inspect.json')
    $s = [IO.File]::Open($snapshot, 'CreateNew', 'Write', 'None')
    try { $bytes=[Text.Encoding]::UTF8.GetBytes($json); $s.Write($bytes,0,$bytes.Length) } finally { $s.Dispose() }
    if ($view.volumeSerial -ne $meta.guest.volumeSerial -or $view.recordSize -ne $meta.guest.recordSize -or
        $view.LogicalSectorSize -ne 512 -or $view.PhysicalSectorSize -ne 4096 -or $view.ClusterSize -ne 65536 -or
        ($view.volumeFlags -band 1) -or $view.journalStatus -notin @('Clean','NothingToReplay')) {
        throw "$Stage offline identity, geometry or clean-state check failed. Preserve the evidence."
    }
    Write-Host "$Stage  $receipt  FILE=$($view.recordSize) initialized slots=$($view.records.Count) journal=$($view.journalStatus)"
    [pscustomobject]@{ Receipt=$receipt; Slots=$view.records.Count }
}
$format = New-Checkpoint 'format' ''
if ($format.Slots -le 24) { throw 'This geometry has no initialized ordinary target slot at or above 24.' }
foreach ($stage in @('control','root','security')) { [void](New-Checkpoint $stage $format.Receipt) }
$seed = New-Checkpoint 'seed' $format.Receipt $format.Slots
foreach ($stage in @('seed-control','ordinary')) { [void](New-Checkpoint $stage $seed.Receipt) }
