ID = 'UDF-INV-LVID-006'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid', offset=12, size=4, value=lambda v: v.num('lvid', 12, 4) + 1)]
