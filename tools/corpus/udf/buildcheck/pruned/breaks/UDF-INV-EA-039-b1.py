ID = 'UDF-INV-EA-039'; ELEMENT = 1
BASE = 'UDF-EA-031-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=16, size=1, value=1, old=0),
         dict(at='ea:/f+72', offset=0, size=2, value=lambda v: v.num('ea:/f+72', 0, 2) + 1, old=0x05C7)]
SUBJECT = '/f'
