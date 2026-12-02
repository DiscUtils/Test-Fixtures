# Loaded only for the three pressure stages after disk/volume verification.
function Get-F19PressureSample([string]$Root) {
    $drive = $Root.Substring(0, 2)
    $v = [F19Volume]::Geometry($drive)
    [ordered]@{
        utc = [DateTime]::UtcNow.ToString('o')
        available = [IO.DriveInfo]::new($Root).AvailableFreeSpace
        freeClusters = [BitConverter]::ToInt64($v, 24)
        mftValidBytes = [BitConverter]::ToInt64($v, 56)
        low = @([F19Volume]::LiveLowRecords($drive))
    }
}

function Get-F19PressureStop($Sample) {
    foreach ($r in $Sample.low) {
        if ($r.Slot -ge 16) { return 'live-16-23' }
        if ($r.BaseReference -match '^(?!0000)[0-9A-F]{4}000000000000$') { return 'possible-mft-extension' }
    }
}

# Restrict capacity outcomes to Windows errors from the specimen write itself.
function Get-F19SpaceError($Exception) {
    for ($e = $Exception; $null -ne $e; $e = $e.InnerException) {
        if ($e -is [IO.IOException]) {
            switch ($e.HResult) {
                -2147024784 { return 'disk-full-112' }
                -2147024857 { return 'handle-disk-full-39' }
                -2147024582 { return 'disk-resources-314' }
                -2147024231 { return 'filesystem-limitation-665' }
            }
        }
    }
}

function Test-F19Deadline($Limits) { [DateTime]::UtcNow.Ticks -ge [long]$Limits.deadlineTicks }

function Get-F19PressureTarget($Root, $Target, [string]$ExpectedBytes) {
    if ($Target.leaf -notmatch '^f19-p-[0-9]{4}\.bin$' -or $Target.slot -lt 16 -or $Target.slot -gt 23) {
        throw 'Invalid low-slot target.'
    }
    $path = Join-Path $Root $Target.leaf
    $item = Get-Item -LiteralPath $path
    if (($item.Attributes -band ([IO.FileAttributes]::ReparsePoint -bor [IO.FileAttributes]::Directory)) -or
        $item.Length -ne 3) { throw 'Expected an ordinary three-byte target.' }
    $id = Get-F19FileId $path
    if ($id.fileId -ne $Target.fileId -or $id.slot -ne $Target.slot -or $id.sequence -ne $Target.sequence -or
        [BitConverter]::ToString([IO.File]::ReadAllBytes($path)) -ne $ExpectedBytes) { throw 'Target reference or data mismatch.' }
    $id.leaf = $Target.leaf
    $id
}

function Invoke-F19PressureWorkload($Job, [string]$Root, $Result) {
    $limit = $Job.pressureLimits
    if ($limit.files -lt 1 -or $limit.files -gt 1024 -or $limit.fillerMiB -lt 1 -or $limit.fillerMiB -gt 1000) {
        throw 'Invalid pressure budget.'
    }
    if ($Job.stage -eq 'pressure-control') { return }
    if ($Job.stage -eq 'pressure-overwrite') {
        $target = Get-F19PressureTarget $Root $Job.sourceTarget '11-22-33'
        if (Test-F19Deadline $limit) { $Result.overwriteStop='time-budget'; return }
        Invoke-F19Action 'Overwrite the verified low-slot file in place' {
            try {
                $s = [IO.File]::Open($target.path, 'Open', 'ReadWrite', 'None')
                try { $s.Write([byte[]](0xaa,0xbb,0xcc),0,3); $s.Flush($true) } finally { $s.Dispose() }
            } catch {
                $reason = Get-F19SpaceError $_.Exception
                if (-not $reason) { throw }
                $Result.overwriteStop = $reason
                $Result.refusal = $_.Exception.ToString()
            }
        }
        if ($Result.Contains('overwriteStop')) { return }
        $Result.overwriteStop = 'written'
        $Result.target = Get-F19PressureTarget $Root $target 'AA-BB-CC'
        return
    }

    $files = [Collections.Generic.List[object]]::new()
    $history = [Collections.Generic.List[object]]::new()
    $p = [ordered]@{ limits=$limit; files=$files; created=0; samples=$history; stop=$null; lastOperation=$null
        fillerLength=0L; fillerAllocated=0L; preparation=$null; refusal=$null }
    $Result.pressure = $p
    $sample = Get-F19PressureSample $Root
    $history.Add($sample)
    $p.stop = Get-F19PressureStop $sample
    $buffer = [byte[]]::new(4MB)
    [Random]::new(1905).NextBytes($buffer)
    $filler = Join-Path $Root 'f19-p-0001.bin'
    $filling = $true
    while (-not $p.stop) {
        if (Test-F19Deadline $limit) { $p.stop='time-budget'; break }
        if ($p.fillerLength -ge [long]$limit.fillerMiB * 1MB) { $p.stop='filler-budget'; break }
        if ($p.created -ge $limit.files) { $p.stop='file-budget'; break }
        # Consume some ordinary FILEs first. Leave one available cluster for the
        # subsequent resident creates, which can still require MFT/index growth.
        $room = [long]$sample.available - 65536
        if ($filling -and $p.created -ge 16 -and $room -lt 65536) { $filling = $false }
        $create = $p.created -lt 16 -or -not $filling
        $newId = $null
        if ($create) {
            $leaf = 'f19-p-{0:D4}.bin' -f ($p.created + 1)
            $path = Join-Path $Root $leaf
            $p.lastOperation = "create $leaf"
        } else {
            # End at a cluster boundary, including the initial three seed bytes.
            $next = [Math]::Min([long]$limit.fillerMiB * 1MB,
                ([long][Math]::Floor($p.fillerLength / 65536) * 65536) + [Math]::Min([long]$buffer.Length, $room - $room % 65536))
            $count = [int]($next - $p.fillerLength)
            if ($count -le 0) { throw 'Invalid filler extent.' }
            $p.lastOperation = "extend filler to $next bytes"
        }
        try {
            if ($create) {
                $s = [IO.File]::Open($path,'CreateNew','Write','None')
                $p.created++
                try { $s.Write([byte[]](0x11,0x22,0x33),0,3); $s.Flush($true) } finally { $s.Dispose() }
            } else {
                $s = [IO.File]::Open($filler,'Open','Write','None')
                try {
                    if ($s.Length -ne $p.fillerLength) { throw 'Unexpected filler length.' }
                    $s.SetLength($next)
                    $s.Position = $p.fillerLength
                    $s.Write($buffer,0,$count)
                    $s.Flush($true)
                } finally { $s.Dispose() }
            }
        } catch {
            $p.stop = Get-F19SpaceError $_.Exception
            if (-not $p.stop) { throw }
            $p.refusal = $_.Exception.ToString()
            break
        }
        if ($create) {
            $newId = Get-F19FileId $path
            $newId.leaf = $leaf
            $files.Add($newId)
        }
        if (-not $create -or $p.created -eq 1) {
            $item = Get-Item -LiteralPath $filler
            if ($item.Attributes -band ([IO.FileAttributes]::Compressed -bor [IO.FileAttributes]::SparseFile -bor [IO.FileAttributes]::ReparsePoint)) {
                throw 'Expected ordinary uncompressed filler.'
            }
            $p.fillerLength = $item.Length
            $p.fillerAllocated = [F19Volume]::AllocationSize($filler)
            if ($p.fillerAllocated -gt [long]$limit.fillerMiB * 1MB) { throw 'Filler allocation exceeded its limit.' }
        }
        $previous = $sample
        $sample = Get-F19PressureSample $Root
        $p.stop = Get-F19PressureStop $sample
        if ($newId -and $newId.slot -in (16..23)) {
            if (-not @($sample.low | Where-Object { $_.Slot -eq $newId.slot -and $_.Sequence -eq $newId.sequence }).Count) {
                throw 'File ID and live FILE query disagree.'
            }
            $Result.target = Get-F19PressureTarget $Root $newId '11-22-33'
            $p.stop = 'resident-candidate'
        }
        if ($p.stop -or $sample.mftValidBytes -ne $previous.mftValidBytes -or -not $create) { $history.Add($sample) }
    }
    $p.atStop = Get-F19PressureSample $Root
    if ([IO.File]::Exists($filler)) {
        $p.fillerAtStop = @{ length=(Get-Item -LiteralPath $filler).Length; allocated=[F19Volume]::AllocationSize($filler) }
    }
    # Free only our separately identified high-slot filler, before the common seal.
    if ($Result.target -and $Result.target.leaf -ne 'f19-p-0001.bin' -and $p.fillerLength -gt 3 -and
        $p.atStop.available -lt 4MB) {
        $id = Get-F19FileId $filler
        if ($id.fileId -ne $files[0].fileId -or $id.slot -lt 24) { throw 'Filler reference changed.' }
        $p.preparation = [ordered]@{ action='truncate filler'; fileId=$id.fileId; lengthBefore=$p.fillerLength }
        $s = [IO.File]::Open($filler,'Open','Write','None')
        try { $s.SetLength(0); $s.Flush($true) } finally { $s.Dispose() }
        $p.preparation.after = Get-F19PressureSample $Root
        $p.preparation.lengthAfter = (Get-Item -LiteralPath $filler).Length
        $Result.target = Get-F19PressureTarget $Root $Result.target '11-22-33'
    }
}
