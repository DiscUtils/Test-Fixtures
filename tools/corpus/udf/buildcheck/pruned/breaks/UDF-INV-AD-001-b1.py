ID = 'UDF-INV-AD-001'; ELEMENT = 1
BASE = 'UDF-AD-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=212, size=4, value=lambda v: v.num('fe:/f', 56, 8) - 1, old=100),
         dict(at='fe:/f', offset=10, size=2, value=299, old=300, extra='how: the CRC length (216 + L_EA + L_AD - 16) is recomputed with the new L_AD')]
SUBJECT = '/f'
