<# Settles S3, S6, S8, S10, S14 of the scope report, on volumes inside the machine. No old Windows is needed. #>
. "$PSScriptRoot\..\lab.ps1"
function Out { process { Say "  $_" } }
Invoke-Job s-forms {
    # S3, S8, S10, S14 on one volume
    Invoke-Guest 'S3 S8 S10 S14' -Limit 300 {
        $o = New-Scratch mix 32MB 512 mix '/Q'; "format exit $made"
        # S3: 60 files with a descriptor each, one of them with 400 entries
        1..60 | ForEach-Object { 'a' | Set-Content "S:\acl$_.txt"; $s = Get-Acl "S:\acl$_.txt"; $s.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]"S-1-5-21-1-2-3-$(1000 + $_)", 'Read', 'Allow')); Set-Acl "S:\acl$_.txt" $s }
        'a' | Set-Content S:\aclbig.txt; $s = Get-Acl S:\aclbig.txt; 1..400 | ForEach-Object { $s.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]"S-1-5-21-1-2-3-$(5000 + $_)", 'Read', 'Allow')) }; Set-Acl S:\aclbig.txt $s
        # S10: a case-sensitive folder beside an ordinary one
        mkdir S:\plain, S:\cased | Out-Null; Invoke-Native fsutil file setCaseSensitiveInfo S:\cased enable
        [IO.File]::WriteAllText('S:\cased\a.txt', 'lower'); [IO.File]::WriteAllText('S:\cased\A.TXT', 'upper'); "names in cased: $((Get-ChildItem S:\cased).Name -join ' ')"
        # S8: a committed transaction
        Invoke-Native $ref txf S:\txf.txt 'in a transaction' commit; "txf exit $LASTEXITCODE, content: $(Get-Content S:\txf.txt -ErrorAction SilentlyContinue)"
        # S14: write through one link, look at the folder of the other, open it, look again
        mkdir S:\one, S:\two | Out-Null; 'short' | Set-Content S:\one\f.txt; $null = Invoke-Native fsutil hardlink create S:\two\f.txt S:\one\f.txt
        Add-Content S:\one\f.txt ('y' * 5000)
        function Size { (Invoke-Native cmd /c 'dir S:\two' | Where-Object { $_ -match 'f\.txt' }) -replace '\s+', ' ' }
        "S14 before: $(Size)"; $h = [IO.File]::OpenRead('S:\two\f.txt'); "S14 open: $(Size)"; $h.Dispose(); "S14 closed: $(Size)"
        Invoke-Checked $ref list '\\.\S:\' mix C:\corpus\mix.jsonl again; Save-Scratch mix
    } | Out
    Receive-File 'C:/corpus/mix.jsonl' "$script:Run\mix.view.jsonl"; Show-Raw (Receive-Volume mix) '^(version|log|\S+ .*(acl1\.|aclbig|cased|plain|txf|Txf))'
    # S6: convert
    Invoke-Guest 'S6 convert' -May -Limit 300 {
        $o = New-Scratch conv 64MB 512 CONV '/Q' S FAT; "format fat exit $made"; mkdir S:\d | Out-Null; 'from FAT' | Set-Content S:\d\a.txt; [IO.File]::WriteAllBytes('S:\b.bin', [byte[]]::new(70000))
        Invoke-Native cmd /c 'echo CONV| convert S: /FS:NTFS /X /NoSecurity' | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent' }; "convert exit $LASTEXITCODE"; Save-Scratch conv
    } | Out
    $i = Receive-Volume conv; Show-Raw $i '^(version|log)'
    & $Python -I -c "import sys; b=open(sys.argv[1],'rb').read(); n=len(b)//512; print('boot sector copies at sectors', [k for k in range(n) if b[512*k:512*k+512]==b[:512]], 'of', n)" $i | Out
}
