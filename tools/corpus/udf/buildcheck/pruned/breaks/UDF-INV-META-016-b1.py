ID = 'UDF-INV-META-016'; ELEMENT = 1
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:$mirror', offset=4, size=4, value=lambda v: v.free(1)[0])]
