ID = 'UDF-INV-PMAP-004'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=268, size=4, value=lambda v: v.num('lvd', 264, 4) // 6 + 1, old=1),
         dict(at='rlvd', offset=268, size=4, value=lambda v: v.num('lvd', 264, 4) // 6 + 1, old=1)]
