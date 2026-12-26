ID = 'UDF-INV-PATH-001'; ELEMENT = 0
BASE = 'UDF-FTYPE-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/subject', offset=56, size=8, value=0, old=11),
         dict(at='fe:/subject', offset=64, size=8, value=0, old=11),
         dict(at='fe:/subject', offset=212, size=4, value=0, old=11),
         dict(at='fe:/subject', offset=10, size=2, value=lambda v: 200 + v.num('fe:/subject', 208, 4))]
SUBJECT = '/subject'
