ID = 'UDF-INV-SPACE-039'; ELEMENT = 0
BASE = 'UDF-SPACE-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='use+40', offset=4, size=4, value=lambda v: v.num('pd', 192, 4) - (v.num('use+40', 0, 4) & 0x3FFFFFFF) // v.bs + 1)]
WRITE = [['create', '/n1'], ['write', '/n2', 0, 3000]]
