ID = 'UDF-INV-STREAM-013'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fid:' + nas + '+38', offset=6, size=1, value=0x58, old=b'N')]
