ID = 'UDF-INV-FE-002'; ELEMENT = 1
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='fe:/f1', offset=4, size=1, value=lambda v: v.num('fe:/f1', 4, 1) ^ 0xFF)]
SUBJECT = '/f1'
