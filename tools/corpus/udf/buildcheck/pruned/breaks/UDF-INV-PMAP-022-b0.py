ID = 'UDF-INV-PMAP-022'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
same = 'the bitmap lies at block 0, which the field already holds'
EDITS = [dict(at='pd', offset=88, size=4, value=lambda v: v.num('pd', 64, 4), old=0),
         dict(at='pd', offset=92, size=4, value=lambda v: v.num('pd', 68, 4), same_ok=same),
         dict(at='rpd', offset=88, size=4, value=lambda v: v.num('rpd', 64, 4), old=0, extra='how: repeat on the reserve copy'),
         dict(at='rpd', offset=92, size=4, value=lambda v: v.num('rpd', 68, 4), same_ok=same, extra='how: repeat on the reserve copy')]
