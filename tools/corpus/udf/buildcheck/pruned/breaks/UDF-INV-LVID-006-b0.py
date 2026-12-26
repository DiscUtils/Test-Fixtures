ID = 'UDF-INV-LVID-006'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='lvid', offset=4, size=1, value=lambda v: (v.num('lvid', 4, 1) + 1) % 256)]
