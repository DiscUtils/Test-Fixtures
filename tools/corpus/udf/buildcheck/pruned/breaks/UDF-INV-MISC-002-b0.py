ID = 'UDF-INV-MISC-002'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvidiu', offset=32, size=4, value=lambda v: v.num('lvidiu', 32, 4) + 1)]
