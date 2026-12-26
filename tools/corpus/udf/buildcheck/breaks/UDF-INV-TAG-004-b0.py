ID = 'UDF-INV-TAG-004'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='pvd', offset=4, size=1, value=lambda v: (v.num('pvd', 4, 1) + 1) % 256)]
CONTROL = [dict(at='rpvd', offset=4, size=1, value=lambda v: (v.num('rpvd', 4, 1) + 1) % 256, tag='leave-stale')]
