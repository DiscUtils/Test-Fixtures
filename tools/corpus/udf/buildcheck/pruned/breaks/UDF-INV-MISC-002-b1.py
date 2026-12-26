ID = 'UDF-INV-MISC-002'; ELEMENT = 1
BASE = 'UDF-SPACE-020-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid', offset=80, size=4, value=lambda v: v.num('lvid', 80, 4) - 1)]
