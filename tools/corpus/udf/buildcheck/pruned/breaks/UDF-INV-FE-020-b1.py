ID = 'UDF-INV-FE-020'; ELEMENT = 1
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid+40', offset=0, size=8, value=lambda v: v.num('fe:/f1', 160, 8))]
SUBJECT = '/f1'
WRITE = [['create', '/new']]
