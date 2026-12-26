ID = 'UDF-INV-FSD-004'; ELEMENT = 0
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=404, size=4, value=lambda v: v.num('lvd', 252, 4))]
