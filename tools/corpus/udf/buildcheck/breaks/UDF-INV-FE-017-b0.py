ID = 'UDF-INV-FE-017'; ELEMENT = 0
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f1', offset=168, size=4, value=1, old=0),
         dict(at='fe:/f1', offset=10, size=2, value=lambda v: v.num('fe:/f1', 10, 2) + 1)]
SUBJECT = '/f1'
