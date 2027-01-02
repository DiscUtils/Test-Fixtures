<# S15 through the reader: a WOF volume listed read-only, raw and decoded. -Image: the volume that s-reparse made. #>
param([Parameter(Mandatory)][string]$Image)
. "$PSScriptRoot\..\lab.ps1"
Invoke-Job s-wof-read { $v = Read-Image $Image wof ro; Compare-View $Image $v -May }
