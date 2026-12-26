ID = 'UDF-INV-SPACE-013'; ELEMENT = 0
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=16, size=4, value=lambda v: v.num('sbd', 16) - 8)]
WRITE = [['write', '/new', 0, 3000]]
