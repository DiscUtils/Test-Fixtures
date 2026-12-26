ID = 'UDF-INV-PMAP-042'; ELEMENT = 1
BASE = 'UDF-SPACE-021-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='sbd', offset=4, size=1, value=lambda v: (v.num('sbd', 4, 1) + 1) & 0xFF)]
