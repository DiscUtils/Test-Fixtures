ID = 'UDF-INV-FE-020'; ELEMENT = 0
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f1', offset=160, size=8, value=lambda v: v.num('lvid', 40, 8))]
SUBJECT = '/f1'
WRITE = [['create', '/new']]
