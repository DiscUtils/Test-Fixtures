ID = 'UDF-INV-VDS-014'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=2, size=2, value=lambda v: 3 if v.num('pvd', 2, 2) == 2 else 2)]
