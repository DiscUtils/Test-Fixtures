ID = 'UDF-INV-EA-039'; ELEMENT = 0
BASE = 'UDF-EA-031-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=17, size=1, value=0x58, old=0x2A),
         dict(at='ea:/f+72', offset=0, size=2, value=lambda v: v.num('ea:/f+72', 0, 2) + 46, old=0x05C7)]
SUBJECT = '/f'
