ID = 'UDF-INV-FSD-019'; ELEMENT = 0
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=400, size=4, value=lambda v: 2 * v.bs, old=lambda v: v.bs)]
