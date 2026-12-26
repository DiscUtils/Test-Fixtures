CASE = 'UDF-STREAM-021'; ROUTE = 0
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
entrycopy(100)
entrycopy(101)
take(102)
d[sd + 256:sd + 300] = fid(b'\x08inicb', 100, SD)
d[sd + 300:sd + 344] = fid(b'\x08ext', 101, SD)
d[pb(102):pb(102) + 5] = b'hello'
lower(3)
save()
PYEOF
'''
EDITS = [
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 128, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 128, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 128, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 328, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8195, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 100, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 5, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 5, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 5, 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 100', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 205, 'at': 'lb:0:100'},
    {'structure': 'allocation descriptors of the stream file at 100 (in-ICB data)', 'field': 'data', 'offset': 216, 'size': 5, 'value': b'hello', 'at': 'lb:0:100'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 101, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 5, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 5, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 8, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 208, 'at': 'lb:0:101'},
    {'structure': 'extendedFileEntry of the stream file at 101', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 1, 'at': 'lb:0:101'},
    {'structure': 'short_ad of the stream file at 101', 'field': 'extLength', 'offset': 216, 'size': 4, 'value': 5, 'at': 'lb:0:101'},
    {'structure': 'short_ad of the stream file at 101', 'field': 'extPosition', 'offset': 220, 'size': 4, 'value': 102, 'at': 'lb:0:101'},
]
CHECKSUM = 'recompute'
CHECKS = [
    holds(lambda i: le(sd(i)[0:2]) == 266 and sd(i)[27] == 13 and good(sd(i))),
    holds(lambda i: le(sd(i)[34:36]) & 7 == 3),
    holds(lambda i: le(sd(i)[56:64]) == 128 and le(sd(i)[64:72]) == 128),
    holds(lambda i: le(sd(i)[212:216]) == 128 and le(sd(i)[10:12]) == 328),
    holds(lambda i: good(sd(i)[216:256]) and sd(i)[234] & 8 == 8),
    holds(lambda i: fidok(sd(i)[256:300], b'\x08inicb', 100, sdn(i))),
    holds(lambda i: fidok(sd(i)[300:344], b'\x08ext', 101, sdn(i))),
    holds(lambda i: blk(i, 100)[216:221] == b'hello'),
    holds(lambda i: le(blk(i, 101)[216:220]) == 5 and le(blk(i, 101)[220:224]) == 102),
    holds(lambda i: blk(i, 102)[:5] == b'hello'),
    holds(lambda i: le(blk(i, 100)[0:2]) == 266 and good(blk(i, 100))),
    holds(lambda i: le(blk(i, 100)[12:16]) == 100),
    holds(lambda i: blk(i, 100)[27] == 5),
    holds(lambda i: le(blk(i, 100)[34:36]) == 0x2003),
    holds(lambda i: le(blk(i, 100)[56:64]) == 5 and le(blk(i, 100)[64:72]) == 5),
    holds(lambda i: le(blk(i, 100)[212:216]) == 5 and le(blk(i, 100)[10:12]) == 205),
    holds(lambda i: le(blk(i, 101)[0:2]) == 266 and good(blk(i, 101))),
    holds(lambda i: le(blk(i, 101)[12:16]) == 101),
    holds(lambda i: blk(i, 101)[27] == 5),
    holds(lambda i: le(blk(i, 101)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 101)[56:64]) == 5 and le(blk(i, 101)[64:72]) == 5),
    holds(lambda i: le(blk(i, 101)[212:216]) == 8 and le(blk(i, 101)[10:12]) == 208),
    holds(lambda i: le(blk(i, 101)[72:80]) == 1),
    holds(lambda i: not sbit(i, 100) and not sbit(i, 101) and not sbit(i, 102)),
    ('lvid', 80, 4, freebits),
    *tags('lvid'),
]
