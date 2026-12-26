ID = 'UDF-INV-AD-026'; ELEMENT = 0
BASE = 'UDF-AD-044-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ad:/f:0', offset=4, size=4, value=lambda v: v.num('ad:/f:0', 0, 4) + 1)]
SUBJECT = '/f'
