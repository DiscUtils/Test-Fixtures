ID = 'UDF-INV-VDS-020'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp', offset=16, size=4, value=lambda v: 256 * v.bs, old=8192)]
