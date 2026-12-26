ID = 'UDF-INV-META-015'; ELEMENT = 1
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:$main', offset=0, size=4, value=lambda v: v.num('ads:$main', 0) - v.bs)]
