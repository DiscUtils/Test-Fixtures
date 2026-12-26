ID = 'UDF-INV-SPACE-003'; ELEMENT = 0
BASE = 'UDF-SPACE-010-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=20, size=4, value=lambda v: v.num('sbd', 20) - 1)]
WRITE = [['create', '/new']]
