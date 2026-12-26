ID = 'UDF-INV-AD-003'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='aed:0:/a', offset=20, size=4, value=8, old=16),
         dict(at='aed:0:/a+24', offset=0, size=4, value=lambda v: 0xC0000000 | v.bs),
         dict(at='aed:0:/a+24', offset=4, size=4, value=lambda v: v.lbn('aed:0:/a'))]
SUBJECT = '/a'
