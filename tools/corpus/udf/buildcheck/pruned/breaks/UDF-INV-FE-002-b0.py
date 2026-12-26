ID = 'UDF-INV-FE-002'; ELEMENT = 0
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f1', offset=12, size=4, value=lambda v: v.num('fe:/f1', 12, 4) + 1)]
SUBJECT = '/f1'
