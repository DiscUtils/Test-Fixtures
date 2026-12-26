ID = 'UDF-INV-REV-002'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvidiu', offset=40, size=2, value=lambda v: v.num('lvidiu', 42, 2) + 1)]
