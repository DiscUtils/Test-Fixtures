ID = 'UDF-INV-SPACE-036'; ELEMENT = 1
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=149, size=1, value=lambda v: v.num('sbd', 149, 1) & ~0x01)]
WRITE = [['create', '/n1'], ['write', '/n2', 0, 3000]]
