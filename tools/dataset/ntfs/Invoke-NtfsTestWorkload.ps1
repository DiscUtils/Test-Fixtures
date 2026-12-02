# Loaded by Invoke-NtfsDiskStage after it verifies the disposable disk and volume.
# File operations require neither Hyper-V nor the Storage module.
function Get-F19FileId([string]$Path) {
    $out = & fsutil.exe file queryfileid $Path 2>&1
    if ($LASTEXITCODE -ne 0 -or ($out -join ' ') -notmatch '(?i)\b0x([0-9a-f]{16,32})\b') {
        throw "Cannot obtain file reference for $Path ($out)"
    }
    $hex = $Matches[1].PadLeft(32, '0')
    if ($hex.Substring(0, 16) -ne '0000000000000000') { throw "Unsupported file ID $hex" }
    $ref = [Convert]::ToUInt64($hex.Substring(16), 16)
    [ordered]@{ path = $Path; fileId = $hex; slot = $ref -band [long]281474976710655; sequence = $ref -shr 48 }
}

function Invoke-NtfsTestWorkload($Job, [string]$Root, $Result) {
    $path = Join-Path $Root 'f19-target.bin'
    switch -Exact ($Job.stage) {
        'format' { return }
        'control' { return }
        'seed-control' { return }
        'root' {
            $Result.target = Get-F19FileId $Root
            if ($Result.target.slot -ne 5) { throw 'Expected the root FILE reference.' }
            $stamp = [datetime]::new(2001, 2, 3, 4, 5, 6, [DateTimeKind]::Utc)
            $Result.rootTimeBefore = [IO.Directory]::GetLastWriteTimeUtc($Root).ToString('o')
            Invoke-F19Action "SetFileTime root last-write UTC $($stamp.ToString('o'))" {
                [F19Volume]::SetRootTime($Root, $stamp)
            }
            $Result.rootTimeAfter = [IO.Directory]::GetLastWriteTimeUtc($Root).ToString('o')
        }
        'security' {
            $file = Join-Path $Root 'f19-acl.bin'
            Invoke-F19Action "Create $file" { [IO.File]::Open($file, 'CreateNew').Dispose() }
            $Result.aclFile = Get-F19FileId $file
            $Result.target = @{ slot = 9; name = '$Secure' }
            $original = (Get-Acl -LiteralPath $file).GetSecurityDescriptorBinaryForm()
            for ($i = 1; $i -le $Job.securityCount; $i++) {
                $sid = [Security.Principal.SecurityIdentifier]::new("S-1-5-21-1708537768-746137067-1060284298-$(10000 + $i)")
                Invoke-F19Action "Set-Acl $file original DACL plus Read Allow $sid" {
                    $acl = [Security.AccessControl.FileSecurity]::new()
                    $acl.SetSecurityDescriptorBinaryForm($original)
                    $rule = [Security.AccessControl.FileSystemAccessRule]::new($sid, 'Read', 'Allow')
                    $acl.AddAccessRule($rule)
                    Set-Acl -LiteralPath $file -AclObject $acl
                }
            }
        }
        'seed' {
            Invoke-F19Action "Create $path with resident-size payload 11 22 33" {
                $s = [IO.File]::Open($path, 'CreateNew')
                try { $s.Write([byte[]](0x11,0x22,0x33), 0, 3) } finally { $s.Dispose() }
            }
            $Result.target = Get-F19FileId $path
            if ($Result.target.slot -lt 24 -or $Result.target.slot -ge $Job.initializedSlots) {
                throw "Ordinary slot $($Result.target.slot) outside measured initialized target range."
            }
        }
        'ordinary' {
            $Result.target = Get-F19FileId $path
            if ($Result.target.fileId -ne $Job.sourceTarget.fileId -or $Result.target.slot -lt 24 -or
                $Result.target.slot -ge $Job.initializedSlots) { throw 'Seed file identity or range mismatch.' }
            if (([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) -or
                [BitConverter]::ToString([IO.File]::ReadAllBytes($path)) -ne '11-22-33') {
                throw 'Expected an ordinary file with the exact seed payload.'
            }
            Invoke-F19Action "Overwrite three bytes in place at $path with AA BB CC" {
                $s = [IO.File]::Open($path, 'Open', 'ReadWrite', 'None')
                try { $s.Write([byte[]](0xAA,0xBB,0xCC), 0, 3); $s.Flush($true) } finally { $s.Dispose() }
            }
            if ([BitConverter]::ToString([IO.File]::ReadAllBytes($path)) -ne 'AA-BB-CC') {
                throw 'Ordinary file readback mismatch.'
            }
        }
        default { throw "Unsupported workload $($Job.stage)" }
    }
}
