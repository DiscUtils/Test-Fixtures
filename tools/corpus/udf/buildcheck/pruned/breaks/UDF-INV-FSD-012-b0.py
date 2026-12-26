ID = 'UDF-INV-FSD-012'; ELEMENT = 0
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=32, size=4, value=lambda v: v.num('fsd', 36, 4) | 2, old=1)]
