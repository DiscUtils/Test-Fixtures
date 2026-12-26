ID = 'UDF-INV-META-019'; ELEMENT = 0
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:$bitmap', offset=0, size=4, value=lambda v: v.num('ads:$bitmap', 0) & 0x3FFFFFFF | 0x80000000)]
