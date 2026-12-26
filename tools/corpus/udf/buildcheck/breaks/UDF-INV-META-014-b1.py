ID = 'UDF-INV-META-014'; ELEMENT = 1
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='meta:main', offset=212, size=4, value=lambda v: v.bs + 8)]
CONTROL = [dict(at='meta:mirror', offset=212, size=4, value=lambda v: v.bs + 8)]
