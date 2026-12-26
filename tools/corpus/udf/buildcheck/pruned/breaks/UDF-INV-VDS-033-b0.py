ID = 'UDF-INV-VDS-033'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=60, size=2, value=lambda v: v.num('pvd', 62, 2) + 1, old=2)]
