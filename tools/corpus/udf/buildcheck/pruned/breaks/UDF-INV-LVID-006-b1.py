ID = 'UDF-INV-LVID-006'; ELEMENT = 1
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='lvid', offset=24, size=1, value=lambda v: v.num('lvid', 24, 1) ^ 1)]
