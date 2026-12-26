ID = 'UDF-INV-TAG-007'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=8, size=2, value=lambda v: v.num('pvd', 8, 2) ^ 1)]
CONTROL = [dict(at='rpvd', offset=8, size=2, value=lambda v: v.num('rpvd', 8, 2) ^ 1)]
