ID = 'UDF-INV-FSD-005'; ELEMENT = 0
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='fsd', offset=4, size=1, value=lambda v: v.num('fsd', 4, 1) ^ 0xFF)]
