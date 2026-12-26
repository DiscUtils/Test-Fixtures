ID = 'UDF-INV-STREAM-005'; ELEMENT = 0
BASE = 'UDF-STREAM-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=156, size=4, value=lambda v: v.num('fe:/', 12), old=lambda v: v.num('fsd', 468)),
         dict(at='fe:/', offset=160, size=2, value=0, same_ok='the partition of the root is 0, as the base holds')]
