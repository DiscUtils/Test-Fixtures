ID = 'UDF-INV-PMAP-005'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=264, size=4, value=lambda v: 256 * v.bs - 440 + 1, old=6),
         dict(at='rlvd', offset=264, size=4, value=lambda v: 256 * v.bs - 440 + 1, old=6)]
