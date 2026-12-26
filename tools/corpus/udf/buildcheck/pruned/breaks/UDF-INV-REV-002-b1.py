ID = 'UDF-INV-REV-002'; ELEMENT = 1
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvidiu', offset=44, size=2, value=lambda v: v.num('lvidiu', 42, 2) - 1)]
