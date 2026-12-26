ID = 'UDF-INV-FE-012'; ELEMENT = 1
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f1', offset=56, size=8, value=lambda v: v.num('fe:/f1', 56, 8) // 2)]
SUBJECT = '/f1'
SAYS = ['/f1:size', '/f1:sha256']
