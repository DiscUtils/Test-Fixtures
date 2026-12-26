ID = 'UDF-INV-SPACE-023'; ELEMENT = 1
BASE = 'UDF-SPACE-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='use', offset=34, size=2, value=lambda v: v.num('use', 34, 2) | 3, old=lambda v: v.num('use', 34, 2) & ~7),
         dict(at='lvid', offset=80, size=4, value=0xFFFFFFFF)]
