ID = 'UDF-INV-STREAM-014'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=34, size=2, value=lambda v: v.num('fe:' + nas, 34, 2) & ~0x0400)]
