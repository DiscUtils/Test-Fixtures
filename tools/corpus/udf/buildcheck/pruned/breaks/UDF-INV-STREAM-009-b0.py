ID = 'UDF-INV-STREAM-009'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:$sys', offset=152, size=4, value=lambda v: v.bs, old=0),
         dict(at='fe:$sys', offset=156, size=4, value=lambda v: v.num('fsd', 468), old=0)]
