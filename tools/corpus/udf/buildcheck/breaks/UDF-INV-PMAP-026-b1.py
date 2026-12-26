ID = 'UDF-INV-PMAP-026'; ELEMENT = 1
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at=a, offset=192, size=4, value=lambda v: v.nblocks - v.num('pd', 188)) for a in ('pd', 'rpd')]
