ID = 'UDF-INV-LVID-014'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid', offset=32, size=4, value=lambda v: v.bs),
         dict(at='lvid', offset=36, size=4, value=lambda v: v.at('lvid') // v.bs - 1)]
