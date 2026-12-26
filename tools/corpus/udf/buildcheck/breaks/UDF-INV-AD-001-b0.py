ID = 'UDF-INV-AD-001'; ELEMENT = 0
BASE = 'UDF-AD-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=56, size=8, value=lambda v: v.num('fe:/f', 212, 4) + 1, old=100)]
SUBJECT = '/f'
