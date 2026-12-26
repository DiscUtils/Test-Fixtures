ID = 'UDF-INV-STREAM-009'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=152, size=4, value=lambda v: v.bs, old=0),
         dict(at='fe:' + nas, offset=156, size=4, value=lambda v: v.num('fsd', 468), old=0)]
