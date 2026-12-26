ID = 'UDF-INV-VDS-073'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=192, size=4, value=lambda v: v.nblocks - v.num('pd', 188, 4))]
