ID = 'UDF-INV-FE-004'; ELEMENT = 0
BASE = 'UDF-AD-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=56, size=8, value=lambda v: v.bs - 216 - v.num('fe:/f', 208, 4) + 1, old=100),
         dict(at='fe:/f', offset=64, size=8, value=lambda v: v.bs - 216 - v.num('fe:/f', 208, 4) + 1, old=100),
         dict(at='fe:/f', offset=212, size=4, value=lambda v: v.bs - 216 - v.num('fe:/f', 208, 4) + 1, old=100)]
SUBJECT = '/f'
