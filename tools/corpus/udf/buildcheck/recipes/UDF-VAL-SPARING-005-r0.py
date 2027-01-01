# base UDF-VAL-SPARING-001 route 0 (8 MiB chosen there). Variant 0xFFFFFFF0 of entry 0 written
CASE = 'UDF-VAL-SPARING-005'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img
'''
EDITS = [
    {'structure': 'sparingEntry 0 of the sparing table 0', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 4294967280, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 1 of the sparing table 0', 'field': 'origLocation', 'offset': 64, 'size': 4, 'value': 64, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 0 of the sparing table 1', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 4294967280, 'at': 'sparing:1'},
    {'structure': 'sparingEntry 1 of the sparing table 1', 'field': 'origLocation', 'offset': 64, 'size': 4, 'value': 64, 'at': 'sparing:1'},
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
USED = {0: 4294967280, 1: 64}
def mapped(t, n):
    return lambda i: le(i.sparing_table(0), 60) + 32 * n
for t in (0, 1):
    CHECKS += tagged('st:%d' % t)
    for n in range(32):
        CHECKS.append(('st:%d' % t, 56 + 8 * n, 4, USED.get(n, 0xFFFFFFFF)))
        if n or t:
            CHECKS.append(('st:%d' % t, 60 + 8 * n, 4, mapped(t, n)))
