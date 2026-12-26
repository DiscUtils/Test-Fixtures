ID = 'UDF-INV-LVID-004'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid', offset=32, size=4, value=lambda v: v.bs, old=0),
         dict(at='lvid', offset=36, size=4, value=lambda v: v.num('lvid', 12, 4))]
