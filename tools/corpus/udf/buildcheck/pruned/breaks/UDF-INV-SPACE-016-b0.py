ID = 'UDF-INV-SPACE-016'; ELEMENT = 0
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=20, size=4, value=lambda v: (v.num('pd', 64) & 0x3FFFFFFF) - 24 + 1)]
WRITE = [['write', '/new', 0, 3000]]
