ID = 'UDF-INV-STREAM-016'; ELEMENT = 0
BASE = 'UDF-STREAM-016-r0'; CHECKSUM = 'recompute'
m = 'fe:$sys/*UDF Unique ID Mapping Data'
# the data starts at byte 216 of the entry (no extended attributes): the record's offsets count from there
EDITS = [dict(at=m, offset=34, size=2, value=lambda v: v.num(m, 34, 2) & ~7 | 3),
         dict(at=m, offset=56, size=8, value=64),
         dict(at=m, offset=212, size=4, value=64),
         dict(at=m, offset=10, size=2, value=264),
         dict(at=m + '+216', offset=36, size=4, value=1),
         dict(at=m + '+216', offset=48, size=4, value=16),
         dict(at=m + '+216', offset=52, size=4, value=lambda v: v.lbn('fe:/')),
         dict(at=m + '+216', offset=56, size=4, value=lambda v: v.free(1)[0])]
