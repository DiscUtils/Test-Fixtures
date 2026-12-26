ID = 'UDF-INV-VDS-023'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
# as the record's how: the TD (block 101) to block 102, then block 97 to block 101; the edits set the tag locations
def PREP(v):
    v.copy('seq:5', 'seq:6')
    v.copy('seq:1', 'seq:5')
    v.copy('rseq:5', 'rseq:6')
    v.copy('rseq:1', 'rseq:5')
EDITS = [dict(at='seq:6', offset=12, size=4, value=102),
         dict(at='seq:5', offset=12, size=4, value=101, same_ok='101 is what the TD held there before PREP; the copy put there by PREP holds another'),
         dict(at='seq:5', offset=84, size=128, value=b'\x08B' + bytes(125) + b'\x02'),
         dict(at='seq:5', offset=16, size=4, value=6)]
# BOTH copies: the same descriptors in the reserve sequence, whose blocks have their own numbers
EDITS += [dict(e, at='r' + e['at'], **(dict(value=lambda v, k=int(e['at'][4:]): v.num('rpvd', 12) + k) if e['offset'] == 12 else {})) for e in EDITS]
