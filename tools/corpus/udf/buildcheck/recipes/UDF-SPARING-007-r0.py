# base UDF-SPARING-001 route 0
CASE = 'UDF-SPARING-007'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img
python3 -I - <<'PYCOPY'
# the record's copy: partition packet -> spare packet named by the same entry of table 0, as a relocation does
d = bytearray(open('img.img', 'rb').read())
def u(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def tagok(o): return u(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
BS = next(u(o + 212) for o in range(0, len(d), 512) if u(o, 2) == 6 and tagok(o))
def first(t): return next(o for o in range(0, len(d), BS) if u(o, 2) == t and tagok(o))
start, t0 = u(first(5) + 188), u(first(6) + 440 + 48) * BS
assert d[t0 + 17:t0 + 35] == b'*UDF Sparing Table'
for entry, packet in enumerate([64, 128, 256]):
    m, s = u(t0 + 60 + 8 * entry) * BS, (start + packet) * BS
    d[m:m + 32 * BS] = d[s:s + 32 * BS]
open('img.img', 'wb').write(d)
PYCOPY
'''
EDITS = [
    {'structure': 'sparingEntry 0 of the sparing table 0', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 64, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 1 of the sparing table 0', 'field': 'origLocation', 'offset': 64, 'size': 4, 'value': 128, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 2 of the sparing table 0', 'field': 'origLocation', 'offset': 72, 'size': 4, 'value': 256, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 0 of the sparing table 1', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 64, 'at': 'sparing:1'},
    {'structure': 'sparingEntry 1 of the sparing table 1', 'field': 'origLocation', 'offset': 64, 'size': 4, 'value': 128, 'at': 'sparing:1'},
    {'structure': 'sparingEntry 2 of the sparing table 1', 'field': 'origLocation', 'offset': 72, 'size': 4, 'value': 256, 'at': 'sparing:1'},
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
USED = {0: 64, 1: 128, 2: 256}
def mapped(t, n):
    return lambda i: le(i.sparing_table(0), 60) + 32 * n
for t in (0, 1):
    CHECKS += tagged('st:%d' % t)
    for n in range(32):
        CHECKS.append(('st:%d' % t, 56 + 8 * n, 4, USED.get(n, 0xFFFFFFFF)))
        if n or t:
            CHECKS.append(('st:%d' % t, 60 + 8 * n, 4, mapped(t, n)))
def spare_holds(entry, packet):
    # the spare packet of table 0's entry holds the content of the partition packet (the record's copy)
    def same(i):
        start = le(i.get('pd'), 188)
        return i.block(le(i.sparing_table(0), 60 + 8 * entry), 32) == i.block(start + packet, 32)
    return holds(same)
CHECKS.append(spare_holds(0, 64))
CHECKS.append(spare_holds(1, 128))
CHECKS.append(spare_holds(2, 256))
