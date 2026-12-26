ID = 'UDF-INV-STREAM-012'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=200, size=8, value=lambda v: v.num('fe:$sys', 200, 8) + 1,
              old=lambda v: v.num('fe:$sys', 200, 8))]
