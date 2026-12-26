ID = 'UDF-INV-AD-018'; ELEMENT = 0
BASE = 'UDF-AD-016-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ad:/f:0', offset=0, size=4, value=lambda v: v.num('ad:/f:0', 0, 4) + 1, old=0x80000800)]
SUBJECT = '/f'
