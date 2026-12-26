ID = 'UDF-INV-PMAP-005'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=264, size=4, value=lambda v: v.bs - 439, old=6),
         dict(at='rlvd', offset=264, size=4, value=lambda v: v.bs - 439, old=6)]
