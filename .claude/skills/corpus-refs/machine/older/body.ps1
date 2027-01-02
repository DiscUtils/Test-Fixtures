# In a machine of Windows Server 2016, 2019 or 2022: writes the volume of disk T0 by steps.job; end.txt says close, cut or first (the first part, then closed).
$d = Get-Target T0; $end = (Get-Content C:\corpus\job\end.txt).Trim(); $slug = (Get-Content C:\corpus\job\slug.txt).Trim(); $L = New-TargetPartition T0
$x = Invoke-Format $L @('/FS:ReFS', '/Q', '/A:4096'); if ($x) { throw "format: $x $script:FormatText" }; "# format.com ${L}: /FS:ReFS /Q /A:4096 /V:corpus /Y"
function Invoke-Steps($part) { & C:\corpus\job\refsref.exe run C:\corpus\job\steps.job "${L}:" $slug $part; if ($LASTEXITCODE) { throw "steps, part ${part}: $LASTEXITCODE" } }
if ($end -eq 'cut') { Invoke-Steps 1; '---'; Invoke-Steps 2; Stop-Hard }
Invoke-Steps $(if ($end -eq 'first') { 1 } else { 0 }); Close-Target T0; '# offline: yes'
