ID = 'UDF-INV-SPACE-001'; ELEMENT = 0
BASE = 'UDF-SPACE-010-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=24, size=1, value=lambda v: v.num('sbd', 24, 1) | 1)]
WRITE = [['create', '/new']]
