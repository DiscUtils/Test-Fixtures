ID = 'UDF-INV-VDS-006'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:0', offset=4, size=2, value=lambda v: v.num('pmap:0', 4, 2) + 1, old=0)]
