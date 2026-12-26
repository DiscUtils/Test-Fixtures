ID = 'UDF-INV-FE-007'; ELEMENT = 0
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f1', offset=172, size=4, value=lambda v: v.bs - 176 - v.num('fe:/f1', 168, 4) + 16, old=8)]
SUBJECT = '/f1'
