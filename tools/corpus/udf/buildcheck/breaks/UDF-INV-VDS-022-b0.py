ID = 'UDF-INV-VDS-022'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
# as the record's how: the TD (block 101) to block 102, then block 96 to block 101; the edits set the tag locations
def PREP(v):
    v.copy('seq:5', 'seq:6')
    v.copy('seq:0', 'seq:5')
    v.copy('rseq:5', 'rseq:6')
    v.copy('rseq:0', 'rseq:5')
EDITS = [dict(at='seq:6', offset=12, size=4, value=102),
         dict(at='seq:5', offset=12, size=4, value=101, same_ok='101 is what the TD held there before PREP; the copy put there by PREP holds another'),
         dict(at='seq:5', offset=20, size=4, value=1),
         dict(at='seq:5', offset=16, size=4, value=lambda v: v.num('pvd', 16) + 1),
         dict(at='seq:5', offset=24, size=32, value=b'\x08B' + bytes(29) + b'\x02')]
# BOTH copies: the same descriptors in the reserve sequence, whose blocks have their own numbers
EDITS += [dict(e, at='r' + e['at'], **(dict(value=lambda v, k=int(e['at'][4:]): v.num('rpvd', 12) + k) if e['offset'] == 12 else {})) for e in EDITS]
