ID = 'UDF-INV-VDS-034'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=64, size=4, value=lambda v: v.num('pvd', 68) | 2, old=1)]
