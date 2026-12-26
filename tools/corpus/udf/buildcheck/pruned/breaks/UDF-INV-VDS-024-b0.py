ID = 'UDF-INV-VDS-024'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
# as the record's how: the TD (block 101) to block 102, then block 99 to block 101; the edits set the tag locations
def PREP(v):
    v.copy('seq:5', 'seq:6')
    v.copy('seq:3', 'seq:5')
EDITS = [dict(at='seq:6', offset=12, size=4, value=102),
         dict(at='seq:5', offset=12, size=4, value=101, same_ok='101 is what the TD held there before PREP; the copy put there by PREP holds another'),
         dict(at='seq:5', offset=20, size=4, value=lambda v: v.num('seq:5', 20) + 1),
         dict(at='seq:5', offset=10, size=2, value=lambda v: v.num('seq:5', 10, 2) + 8)]
