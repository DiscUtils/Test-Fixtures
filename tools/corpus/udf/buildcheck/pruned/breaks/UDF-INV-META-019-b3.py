ID = 'UDF-INV-META-019'; ELEMENT = 3
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lb:0:3', offset=16, size=4, value=lambda v: v.num('lb:0:3', 16) - 1)]
