ID = 'UDF-INV-AD-021'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'recompute'
# /a: short_ad 0..35 data, 36 the type-3 one; the AED holds 2 (bytes 24 and 32). Every value is read before any edit
EDITS = [dict(at='aed:0:/a+40', offset=0, size=8, value=lambda v: v.get('aed:0:/a')[32:40]),
         dict(at='aed:0:/a+32', offset=0, size=8, value=lambda v: v.get('aed:0:/a')[24:32]),
         dict(at='aed:0:/a+24', offset=0, size=8, value=lambda v: v.get('ad:/a:35')),
         dict(at='aed:0:/a', offset=20, size=4, value=24, old=16),
         dict(at='aed:0:/a', offset=10, size=2, value=32, old=24),
         dict(at='ad:/a:35', offset=0, size=8, value=lambda v: v.get('ad:/a:36')),
         dict(at='ad:/a:36', offset=0, size=8, value=lambda v: v.get('ad:/a:35'))]
SUBJECT = '/a'
