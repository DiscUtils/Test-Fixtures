ID = 'UDF-INV-META-019'; ELEMENT = 0
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lb:0:3', offset=12, size=4, value=lambda v: v.num('ads:$bitmap', 4) + 1, old=lambda v: v.num('ads:$bitmap', 4))]
