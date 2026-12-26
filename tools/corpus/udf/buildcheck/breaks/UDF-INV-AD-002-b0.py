ID = 'UDF-INV-AD-002'; ELEMENT = 0
BASE = 'UDF-AD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=34, size=2, value=lambda v: v.num('fe:/f', 34, 2) & ~7 | 4)]
SUBJECT = '/f'
