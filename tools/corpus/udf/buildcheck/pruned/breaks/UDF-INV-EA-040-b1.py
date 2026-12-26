ID = 'UDF-INV-EA-040'; ELEMENT = 1
BASE = 'UDF-EA-061-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=8, size=4, value=lambda v: v.num('ea:/f+24', 8, 4) - 4, old=56),
         dict(at='ea:/f+24', offset=12, size=4, value=lambda v: v.num('ea:/f+24', 12, 4) - 4, old=8),
         dict(at='ea:/f+72', offset=0, size=2, value=lambda v: v.num('ea:/f+72', 0, 2) - 8, old=0x06DA)]
SUBJECT = '/f'
