ID = 'UDF-INV-FSD-011'; ELEMENT = 1
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=30, size=2, value=lambda v: v.num('fsd', 28, 2) - 1, old=3)]
