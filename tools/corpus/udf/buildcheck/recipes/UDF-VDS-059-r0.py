CASE = 'UDF-VDS-059'; ROUTE = 0
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=cdr --udfrev=0x0201 --blocksize=2048 --minblocks=2048 img.img
python3 -I - <<'PYEOF'
import struct
NAME = 'img.img'
d = bytearray(open(NAME, 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
    d[o:o + len(v)] = v
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, at=16):
    a = 256 * BS
    n, loc = le(a + at) // BS, le(a + at + 4)
    return next(b * BS for b in range(loc, loc + n) if le(b * BS, 2) == t)
def P(n): return (le(vds(5) + 188) + n) * BS
def LVID(): return le(vds(6) + 436) * BS
def rootfe(): return P(le(P(le(vds(6) + 252)) + 404))
def save(name=NAME): open(name, 'wb').write(d)
for at in (16, 24):
    a = 256 * BS
    loc = le(a + at + 4)
    s = [bytes(d[(loc + n) * BS:(loc + n + 1) * BS]) for n in range(6)]
    assert [int.from_bytes(x[:2], 'little') for x in s[:5]] == [1, 6, 5, 7, 4], 'mkudffs sequence order differs from the record'
    for n, x in ((1, s[2]), (2, s[3]), (3, s[1])):
        put((loc + n) * BS, x)
    for n in (1, 2, 3):
        put((loc + n) * BS + 12, loc + n)
    if at == 24:
        for n in range(5):
            o = (loc + n) * BS
            put(o + 16, le(o + 16) + 16)
    for n in range(5):
        if at == 24 or n in (1, 2, 3):
            retag((loc + n) * BS)
save()
PYEOF
'''
def start(i, res):
    return le(i.avdp(), 28 if res else 20)
def d_(i, res, n):
    return i.block(start(i, res) + n)
CHECKS = [('lvd', 212, 4, 2048), ('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('vatfe', 27, 1, 248)]
for res, loc in ((False, 'seq:'), (True, 'rseq:')):
    for n, ident in enumerate((1, 5, 7, 6, 4)):
        CHECKS.append((loc + str(n), 0, 2, ident))
        CHECKS.append((loc + str(n), 12, 4, lambda i, res=res, n=n: start(i, res) + n))
        CHECKS.append(sealed(loc + str(n)))
for n in range(5):
    CHECKS.append(('rseq:%d' % n, 16, 4, lambda i, n=n: le(d_(i, False, n), 16) + 16))
