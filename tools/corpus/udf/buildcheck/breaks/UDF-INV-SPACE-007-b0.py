ID = 'UDF-INV-SPACE-007'; ELEMENT = 0
BASE = 'UDF-SPACE-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='use', offset=36, size=4, value=lambda v: v.bs - 39, old=8),
         dict(at='lvid', offset=80, size=4, value=0xFFFFFFFF)]
