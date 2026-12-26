ID = 'UDF-INV-SPACE-003'; ELEMENT = 1
BASE = 'UDF-SPACE-010-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=20, size=4, value=lambda v: v.num('sbd', 20) - 1),
         dict(at='lvid', offset=80, size=4, value=0xFFFFFFFF)]
WRITE = [['create', '/new']]
