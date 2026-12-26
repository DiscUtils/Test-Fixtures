CASE = 'UDF-STREAM-023'; ROUTE = 0
# 4096 blocks (chosen for <blocks>); the builder's free blocks are partition blocks 100 on (chosen). The FID bytes, the block
# copies, the space bitmap bits and the relative LVID count are not editor values: raw bytes in HOST.
# Offsets of allocation-descriptor edits are into the block (the record's offset + 216).

def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim no locator reaches (2: it holds)

def blk(i, n): return i.block(i.pstart(0) + n)            # block n of partition 0
def sdn(i): return le(i.fsd()[468:472])
def sd(i): return blk(i, sdn(i))
def sbit(i, n): return i.block(i.pstart(0) + le(i.get('pd')[68:72]))[24 + n // 8] >> (n % 8) & 1
def freebits(i):
    p = i.get('pd'); n = le(p[192:196])
    m = i.block(i.pstart(0) + le(p[68:72]), -(-(24 + (n + 7) // 8) // i.bs))[24:]
    return sum(m[k // 8] >> (k % 8) & 1 for k in range(n))
def fidok(b, name, target, at):
    return (le(b[0:2]) == 257 and good(b) and le(b[10:12]) == len(b) - 16 and le(b[12:16]) == at and le(b[16:18]) == 1 and b[18] == 0
            and b[19] == len(name) and le(b[20:24]) == 512 and le(b[24:28]) == target and le(b[28:30]) == 0 and le(b[36:38]) == 0
            and b[38:38 + len(name)] == name)
HOST = r'''
$MKUDFFS --new-file --udfrev=0x0201 --blocksize=512 --ad=inicb img.img 4096
python3 -I - <<'PYEOF'
import struct
d = bytearray(open('img.img', 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4): d[o:o + n] = v.to_bytes(n, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(o): d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
def seal(o): put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2); csum(o)
bs = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(ident):
    a = 256 * bs
    n, loc = le(a + 16) // bs, le(a + 20)
    return next(b * bs for b in range(loc, loc + n) if le(b * bs, 2) == ident)
pd, lvd = vds(5), vds(6)
P = le(pd + 188)
def pb(n): return (P + n) * bs
def lvid():
    n, loc = le(lvd + 432) // bs, le(lvd + 436)
    hit = None
    for b in range(loc, loc + n):
        if le(b * bs, 2) != 9: break
        hit = b * bs
    return hit
def save(): open('img.img', 'r+b').write(d)
fsd = pb(le(lvd + 252))
SD = le(fsd + 468)                      # streamDirectoryICB of the file set descriptor
sd = pb(SD)
assert le(sd, 2) == 266 and d[sd + 27] == 13, 'no stream directory EFE'
sbd = pb(le(pd + 68))
def bit(n): return d[sbd + 24 + n // 8] >> (n % 8) & 1
def take(n):
    assert bit(n) and not any(d[pb(n):pb(n) + bs]), 'block %d is not free and blank' % n
    d[sbd + 24 + n // 8] &= ~(1 << n % 8) & 0xFF
def lower(k):
    v = lvid(); put(v + 80, le(v + 80) - k); seal(v)
def entrycopy(n):      # copy block SD to block n; bytes past the 216-byte header zeroed
    take(n)
    d[pb(n):pb(n) + bs] = d[sd:sd + 216] + bytes(bs - 216)
def fid(name, target, at):     # a file identifier descriptor whose tag is in partition block `at`
    size = (38 + len(name) + 3) & ~3
    f = bytearray(size)
    struct.pack_into('<HHBBHHHI', f, 0, 257, 3, 0, 0, le(sd + 6, 2), 0, size - 16, at)
    struct.pack_into('<HBBIIH', f, 16, 1, 0, len(name), bs, target, 0)
    f[38:38 + len(name)] = name
    struct.pack_into('<H', f, 8, crc(f[16:size]))
    f[4] = (sum(f[:4]) + sum(f[5:16])) & 0xFF
    return bytes(f)

take(100)
d[pb(100):pb(100) + bs] = d[sd:sd + bs]
# record edits of the copy's parent FID (tagLocation at 228, icb block at 240): raw, the FID's own CRC and checksum recomputed
f = pb(100) + 216
put(f + 12, 100); put(f + 24, 100); seal(f)
lower(1)
save()
PYEOF
'''
EDITS = [
    {'structure': 'extendedFileEntry of the copy at SD2', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 100, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of path /', 'field': 'streamDirectoryICB.extLength', 'offset': 152, 'size': 4, 'value': 512, 'at': 'path:/'},
    {'structure': 'extendedFileEntry of path /', 'field': 'streamDirectoryICB.logicalBlockNum', 'offset': 156, 'size': 4, 'value': 100, 'at': 'path:/'},
    {'structure': 'extendedFileEntry of path /', 'field': 'streamDirectoryICB.partitionReferenceNum', 'offset': 160, 'size': 2, 'value': 0, 'at': 'path:/'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('fe:/', 152, 4, 512),
    ('fe:/', 156, 4, 100),
    ('fe:/', 160, 2, 0),
    *tags('fe:/'),
    holds(lambda i: sdn(i) != 100 and le(i.fsd()[464:468]) & 0x3FFFFFFF == 512),
    holds(lambda i: good(blk(i, 100)) and le(blk(i, 100)[12:16]) == 100 and blk(i, 100)[27] == 13),
    holds(lambda i: good(blk(i, 100)[216:256]) and le(blk(i, 100)[228:232]) == 100 and le(blk(i, 100)[240:244]) == 100),
    holds(lambda i: good(sd(i)) and le(sd(i)[228:232]) == sdn(i) and le(blk(i, 100)[10:12]) == 240),
    holds(lambda i: blk(i, 100)[16:216] == sd(i)[16:216]),
    holds(lambda i: not sbit(i, 100)),
    ('lvid', 80, 4, freebits),
    *tags('lvid'),
]
