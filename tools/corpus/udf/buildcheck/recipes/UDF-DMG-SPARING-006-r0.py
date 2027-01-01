# base UDF-VAL-SPARING-001 route 0. The mappedLocation of the last edit depends on the base, so HOST writes it
# (entry 1's of table 1); the editor then recomputes the tag of table 1
CASE = 'UDF-DMG-SPARING-006'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img
python3 - <<'EOF'
import struct
d = bytearray(open('img.img', 'rb').read())
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def u(o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def tagok(o):
    return u(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
def cksum(o):
    d[o + 4] = 0
    d[o + 4] = sum(d[o:o + 16]) & 0xFF
def retag(o):
    struct.pack_into('<H', d, o + 8, crc(d[o + 16:o + 16 + u(o + 10, 2)]))
    cksum(o)
BS = next(u(o + 212) for o in range(0, len(d), 512) if u(o, 2) == 6 and tagok(o))
def blocks(ident):
    return [o for o in range(0, len(d), BS) if u(o, 2) == ident and tagok(o)]
def fe(ident, ftype=5):
    f = [o for o in blocks(ident) if d[o + 27] == ftype]
    assert len(f) == 1, 'file entries %d of type %d: %d' % (ident, ftype, len(f))
    return f[0]
def pstart():
    return u(blocks(5)[0] + 188)
def eahd(h, version, serial, loc, impl, app):
    struct.pack_into('<HHBBHHHI', d, h, 262, version, 0, 0, serial, 0, 8, loc)
    struct.pack_into('<II', d, h + 16, impl, app)
    retag(h)
def vatfe():
    return max(o for o in blocks(261) + blocks(266) if d[o + 27] in (0, 248))
t1 = u(blocks(6)[0] + 440 + 52) * BS          # locSparingTable[1] of the sparable map
assert d[t1 + 17:t1 + 35] == b'*UDF Sparing Table', 'no sparing table 1'
d[t1 + 60:t1 + 64] = d[t1 + 68:t1 + 72]       # entry 0 mappedLocation = entry 1's
open('img.img', 'wb').write(d)
EOF
python3 -I - <<'PYCOPY'
# the record's copy: partition packet -> spare packet named by the same entry of table 0, as a relocation does
d = bytearray(open('img.img', 'rb').read())
def u(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def tagok(o): return u(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
BS = next(u(o + 212) for o in range(0, len(d), 512) if u(o, 2) == 6 and tagok(o))
def first(t): return next(o for o in range(0, len(d), BS) if u(o, 2) == t and tagok(o))
start, t0 = u(first(5) + 188), u(first(6) + 440 + 48) * BS
assert d[t0 + 17:t0 + 35] == b'*UDF Sparing Table'
for entry, packet in enumerate([64]):
    m, s = u(t0 + 60 + 8 * entry) * BS, (start + packet) * BS
    d[m:m + 32 * BS] = d[s:s + 32 * BS]
open('img.img', 'wb').write(d)
PYCOPY
'''
EDITS = [
    {'structure': 'sparingTable of the sparing table 0', 'field': 'sequenceNum', 'offset': 52, 'size': 4, 'value': 1, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 0 of the sparing table 0', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 64, 'at': 'sparing:0'},
    {'structure': 'sparingTable of the sparing table 1', 'field': 'sequenceNum', 'offset': 52, 'size': 4, 'value': 2, 'at': 'sparing:1'},
    {'structure': 'sparingEntry 0 of the sparing table 1', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 64, 'at': 'sparing:1'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def tagged(loc, base=0):
    """tag CRC and checksum of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + le(sub(i), 10, 2)])),
            (loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2),
    ('st:0', 48, 2, 32), ('st:1', 48, 2, 32)]
USED = {0: 64}
def mapped(t, n):
    return lambda i: le(i.sparing_table(0), 60) + 32 * n
for t in (0, 1):
    CHECKS += tagged('st:%d' % t)
    for n in range(32):
        CHECKS.append(('st:%d' % t, 56 + 8 * n, 4, USED.get(n, 0xFFFFFFFF)))
        if n:
            CHECKS.append(('st:%d' % t, 60 + 8 * n, 4, mapped(t, n)))
CHECKS += [('st:0', 52, 4, 1), ('st:1', 52, 4, 2),
           ('st:1', 60, 4, lambda i: le(i.sparing_table(1), 68)),
           ('st:0', 60, 4, lambda i: le(i.sparing_table(0), 68) - 32)]
def spare_holds(entry, packet):
    # the spare packet of table 0's entry holds the content of the partition packet (the record's copy)
    def same(i):
        start = le(i.get('pd'), 188)
        return i.block(le(i.sparing_table(0), 60 + 8 * entry), 32) == i.block(start + packet, 32)
    return holds(same)
CHECKS.append(spare_holds(0, 64))
