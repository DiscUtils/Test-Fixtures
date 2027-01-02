$C = $P + 'cases\'; $DACL = 4; $own = 7
function Sd($sddl) { $s = [Security.AccessControl.RawSecurityDescriptor]::new($sddl); $b = [byte[]]::new($s.BinaryLength); $s.GetBinaryForm($b, 0); , $b }
# no access control and no access: a null DACL and an empty one
$d = $C + 'NTFS-VAL-SECURITY-010\'; [F]::Folder($d); foreach ($n in 'null', 'empty') { [F]::Text($d + $n, "a file whose DACL is $n") }
$z = [byte[]]::new(20); $z[0] = 1; $z[2] = 4; $z[3] = 0x80; [F]::Security($d + 'null', $z, $DACL); [F]::Security($d + 'empty', (Sd 'D:'), $DACL)
foreach ($n in 'null', 'empty') { "$n`: $((Get-Acl -LiteralPath "T:\cases\NTFS-VAL-SECURITY-010\$n" -ErrorAction Continue).Sddl)" }
# a DACL of nearly 64 KB
$d = $C + 'NTFS-VAL-SECURITY-009\'; [F]::Folder($d); [F]::Text($d + 'subject', 'a file with a long list of access entries')
$sd = 'O:BAG:BAD:' + (-join (1..1800 | ForEach-Object { "(A;;FR;;;S-1-5-21-1111111111-2222222222-3333333333-$(10000 + $_))" })); $b = Sd $sd; "descriptor of $($b.Length) bytes"; [F]::Security($d + 'subject', $b, $own)
# more than 65536 descriptors, each used once by one file
$d = $C + 'NTFS-VAL-SECURITY-012\'; [F]::Folder($d); [F]::Text($d + 'turned', 'a file that had every descriptor in turn'); $b = Sd 'O:BAG:BAD:(A;;FA;;;BA)(A;;FR;;;S-1-5-21-1-2-3-4)'
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class Turn { [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool SetFileSecurityW(string n, uint i, byte[] s); public static void All(string n, byte[] b, int from, int count) { for (int k = from; k < from + count; k++) { BitConverter.GetBytes(k).CopyTo(b, b.Length - 4); if (!SetFileSecurityW(n, 4, b)) throw new Exception("SetFileSecurity " + Marshal.GetLastWin32Error()); } } }'
$at = -1; foreach ($k in 0..($b.Length - 4)) { if ([BitConverter]::ToUInt32($b, $k) -eq 4 -and $b[$k - 4] -eq 3 -and $b[$k - 8] -eq 2) { $at = $k } }; if ($at -ne $b.Length - 4) { "the last account number is at $at of $($b.Length)"; $s = [Security.AccessControl.RawSecurityDescriptor]::new('D:(A;;FA;;;BA)(A;;FR;;;S-1-5-21-1-2-3-4)'); $b = [byte[]]::new($s.BinaryLength); $s.GetBinaryForm($b, 0) }
[Turn]::All($d + 'turned', $b, 100000, 65700); [F]::Text($d + 'last', 'a file with the last descriptor'); [F]::Security($d + 'last', (Sd 'O:BAG:SYD:(A;;FA;;;BA)(A;;FR;;;WD)(A;;FW;;;AU)'), $own)
Get-ChildItem T:\cases\NTFS-VAL-SECURITY-012 | ForEach-Object { "$($_.Name): $((Get-Acl $_.FullName).Sddl)" }
