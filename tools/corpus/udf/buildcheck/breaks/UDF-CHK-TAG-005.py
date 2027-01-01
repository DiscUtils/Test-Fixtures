ID = 'UDF-CHK-TAG-005'
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='fsd', offset=40, size=4, value=lambda v: v.num('fsd', 40, 4) ^ 1)]
