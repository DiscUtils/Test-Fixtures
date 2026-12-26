ID = 'UDF-INV-STREAM-013'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fid:' + nas, offset=18, size=1, value=0, old=0x10)]
