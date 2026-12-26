ID = 'UDF-INV-VDS-032'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=56, size=2, value=lambda v: v.num('pvd', 58, 2) + 1, old=1)]
