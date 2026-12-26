CASE = 'UDF-STREAM-017'; ROUTE = 0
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
def st(i): return blk(i, 100) + blk(i, 101)
HOST = r'''
$MKUDFFS --new-file --udfrev=0x0201 --blocksize=512 --ad=short img.img 4096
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

assert le(sd + 34, 2) & 7 == 0, 'stream directory is not short_ad'
Pold = le(sd + 220)
parent = bytearray(d[pb(Pold):pb(Pold) + 40])
F1 = 100
take(F1); take(F1 + 1)
for k in range(12): entrycopy(102 + k)
struct.pack_into('<I', parent, 12, F1)
parent[4] = (sum(parent[:4]) + sum(parent[5:16])) & 0xFF
stream = bytes(parent) + b''.join(fid(b'\x08s%02d' % (k + 1), 102 + k, F1 if k < 11 else F1 + 1) for k in range(12))
assert len(stream) == 568
d[pb(F1):pb(F1) + 568] = stream          # F1 and F2 are contiguous
d[sbd + 24 + Pold // 8] |= 1 << Pold % 8      # P freed
lower(13)
save()
PYEOF
'''
EDITS = [
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 0, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 568, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 568, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 2, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream directory', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 8, 'at': 'sysstreams'},
    {'structure': 'short_ad of the stream directory', 'field': 'extLength', 'offset': 216, 'size': 4, 'value': 568, 'at': 'sysstreams'},
    {'structure': 'short_ad of the stream directory', 'field': 'extPosition', 'offset': 220, 'size': 4, 'value': 100, 'at': 'sysstreams'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 102, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 102', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:102'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 103, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 103', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:103'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 104, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 104', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:104'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 105, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 105', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:105'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 106, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 106', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:106'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 107, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 107', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:107'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 108, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 108', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:108'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 109, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 109', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:109'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 110, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 110', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:110'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 111, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 111', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:111'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 112, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 112', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:112'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'icbtag.flags', 'offset': 34, 'size': 2, 'value': 8192, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 113, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'icbtag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'lb:0:113'},
    {'structure': 'extendedFileEntry of the stream file at 113', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'lb:0:113'},
]
CHECKSUM = 'recompute'
CHECKS = [
    holds(lambda i: sd(i)[27] == 13 and good(sd(i))),
    holds(lambda i: le(sd(i)[34:36]) & 7 == 0),
    holds(lambda i: le(sd(i)[56:64]) == 568 and le(sd(i)[64:72]) == 568 and le(sd(i)[72:80]) == 2),
    holds(lambda i: le(sd(i)[212:216]) == 8 and le(sd(i)[10:12]) == 208),
    holds(lambda i: le(sd(i)[216:220]) == 568 and le(sd(i)[220:224]) == 100),
    holds(lambda i: good(st(i)[:40]) and le(st(i)[12:16]) == 100 and st(i)[18] & 8 == 8),
    holds(lambda i: fidok(st(i)[40:84], b'\x08s01', 102, 100)),
    holds(lambda i: fidok(st(i)[84:128], b'\x08s02', 103, 100)),
    holds(lambda i: fidok(st(i)[128:172], b'\x08s03', 104, 100)),
    holds(lambda i: fidok(st(i)[172:216], b'\x08s04', 105, 100)),
    holds(lambda i: fidok(st(i)[216:260], b'\x08s05', 106, 100)),
    holds(lambda i: fidok(st(i)[260:304], b'\x08s06', 107, 100)),
    holds(lambda i: fidok(st(i)[304:348], b'\x08s07', 108, 100)),
    holds(lambda i: fidok(st(i)[348:392], b'\x08s08', 109, 100)),
    holds(lambda i: fidok(st(i)[392:436], b'\x08s09', 110, 100)),
    holds(lambda i: fidok(st(i)[436:480], b'\x08s10', 111, 100)),
    holds(lambda i: fidok(st(i)[480:524], b'\x08s11', 112, 100)),
    holds(lambda i: fidok(st(i)[524:568], b'\x08s12', 113, 101)),
    holds(lambda i: st(i)[568:] == bytes(1024 - 568)),
    holds(lambda i: le(blk(i, 102)[0:2]) == 266 and good(blk(i, 102))),
    holds(lambda i: le(blk(i, 102)[12:16]) == 102),
    holds(lambda i: blk(i, 102)[27] == 5),
    holds(lambda i: le(blk(i, 102)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 102)[56:64]) == 0 and le(blk(i, 102)[64:72]) == 0),
    holds(lambda i: le(blk(i, 102)[212:216]) == 0 and le(blk(i, 102)[10:12]) == 200),
    holds(lambda i: le(blk(i, 102)[72:80]) == 0),
    holds(lambda i: le(blk(i, 103)[0:2]) == 266 and good(blk(i, 103))),
    holds(lambda i: le(blk(i, 103)[12:16]) == 103),
    holds(lambda i: blk(i, 103)[27] == 5),
    holds(lambda i: le(blk(i, 103)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 103)[56:64]) == 0 and le(blk(i, 103)[64:72]) == 0),
    holds(lambda i: le(blk(i, 103)[212:216]) == 0 and le(blk(i, 103)[10:12]) == 200),
    holds(lambda i: le(blk(i, 103)[72:80]) == 0),
    holds(lambda i: le(blk(i, 104)[0:2]) == 266 and good(blk(i, 104))),
    holds(lambda i: le(blk(i, 104)[12:16]) == 104),
    holds(lambda i: blk(i, 104)[27] == 5),
    holds(lambda i: le(blk(i, 104)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 104)[56:64]) == 0 and le(blk(i, 104)[64:72]) == 0),
    holds(lambda i: le(blk(i, 104)[212:216]) == 0 and le(blk(i, 104)[10:12]) == 200),
    holds(lambda i: le(blk(i, 104)[72:80]) == 0),
    holds(lambda i: le(blk(i, 105)[0:2]) == 266 and good(blk(i, 105))),
    holds(lambda i: le(blk(i, 105)[12:16]) == 105),
    holds(lambda i: blk(i, 105)[27] == 5),
    holds(lambda i: le(blk(i, 105)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 105)[56:64]) == 0 and le(blk(i, 105)[64:72]) == 0),
    holds(lambda i: le(blk(i, 105)[212:216]) == 0 and le(blk(i, 105)[10:12]) == 200),
    holds(lambda i: le(blk(i, 105)[72:80]) == 0),
    holds(lambda i: le(blk(i, 106)[0:2]) == 266 and good(blk(i, 106))),
    holds(lambda i: le(blk(i, 106)[12:16]) == 106),
    holds(lambda i: blk(i, 106)[27] == 5),
    holds(lambda i: le(blk(i, 106)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 106)[56:64]) == 0 and le(blk(i, 106)[64:72]) == 0),
    holds(lambda i: le(blk(i, 106)[212:216]) == 0 and le(blk(i, 106)[10:12]) == 200),
    holds(lambda i: le(blk(i, 106)[72:80]) == 0),
    holds(lambda i: le(blk(i, 107)[0:2]) == 266 and good(blk(i, 107))),
    holds(lambda i: le(blk(i, 107)[12:16]) == 107),
    holds(lambda i: blk(i, 107)[27] == 5),
    holds(lambda i: le(blk(i, 107)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 107)[56:64]) == 0 and le(blk(i, 107)[64:72]) == 0),
    holds(lambda i: le(blk(i, 107)[212:216]) == 0 and le(blk(i, 107)[10:12]) == 200),
    holds(lambda i: le(blk(i, 107)[72:80]) == 0),
    holds(lambda i: le(blk(i, 108)[0:2]) == 266 and good(blk(i, 108))),
    holds(lambda i: le(blk(i, 108)[12:16]) == 108),
    holds(lambda i: blk(i, 108)[27] == 5),
    holds(lambda i: le(blk(i, 108)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 108)[56:64]) == 0 and le(blk(i, 108)[64:72]) == 0),
    holds(lambda i: le(blk(i, 108)[212:216]) == 0 and le(blk(i, 108)[10:12]) == 200),
    holds(lambda i: le(blk(i, 108)[72:80]) == 0),
    holds(lambda i: le(blk(i, 109)[0:2]) == 266 and good(blk(i, 109))),
    holds(lambda i: le(blk(i, 109)[12:16]) == 109),
    holds(lambda i: blk(i, 109)[27] == 5),
    holds(lambda i: le(blk(i, 109)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 109)[56:64]) == 0 and le(blk(i, 109)[64:72]) == 0),
    holds(lambda i: le(blk(i, 109)[212:216]) == 0 and le(blk(i, 109)[10:12]) == 200),
    holds(lambda i: le(blk(i, 109)[72:80]) == 0),
    holds(lambda i: le(blk(i, 110)[0:2]) == 266 and good(blk(i, 110))),
    holds(lambda i: le(blk(i, 110)[12:16]) == 110),
    holds(lambda i: blk(i, 110)[27] == 5),
    holds(lambda i: le(blk(i, 110)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 110)[56:64]) == 0 and le(blk(i, 110)[64:72]) == 0),
    holds(lambda i: le(blk(i, 110)[212:216]) == 0 and le(blk(i, 110)[10:12]) == 200),
    holds(lambda i: le(blk(i, 110)[72:80]) == 0),
    holds(lambda i: le(blk(i, 111)[0:2]) == 266 and good(blk(i, 111))),
    holds(lambda i: le(blk(i, 111)[12:16]) == 111),
    holds(lambda i: blk(i, 111)[27] == 5),
    holds(lambda i: le(blk(i, 111)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 111)[56:64]) == 0 and le(blk(i, 111)[64:72]) == 0),
    holds(lambda i: le(blk(i, 111)[212:216]) == 0 and le(blk(i, 111)[10:12]) == 200),
    holds(lambda i: le(blk(i, 111)[72:80]) == 0),
    holds(lambda i: le(blk(i, 112)[0:2]) == 266 and good(blk(i, 112))),
    holds(lambda i: le(blk(i, 112)[12:16]) == 112),
    holds(lambda i: blk(i, 112)[27] == 5),
    holds(lambda i: le(blk(i, 112)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 112)[56:64]) == 0 and le(blk(i, 112)[64:72]) == 0),
    holds(lambda i: le(blk(i, 112)[212:216]) == 0 and le(blk(i, 112)[10:12]) == 200),
    holds(lambda i: le(blk(i, 112)[72:80]) == 0),
    holds(lambda i: le(blk(i, 113)[0:2]) == 266 and good(blk(i, 113))),
    holds(lambda i: le(blk(i, 113)[12:16]) == 113),
    holds(lambda i: blk(i, 113)[27] == 5),
    holds(lambda i: le(blk(i, 113)[34:36]) == 0x2000),
    holds(lambda i: le(blk(i, 113)[56:64]) == 0 and le(blk(i, 113)[64:72]) == 0),
    holds(lambda i: le(blk(i, 113)[212:216]) == 0 and le(blk(i, 113)[10:12]) == 200),
    holds(lambda i: le(blk(i, 113)[72:80]) == 0),
    holds(lambda i: not sbit(i, 100) and not sbit(i, 101) and not sbit(i, 102) and not sbit(i, 103) and not sbit(i, 104) and not sbit(i, 105) and not sbit(i, 106) and not sbit(i, 107) and not sbit(i, 108) and not sbit(i, 109) and not sbit(i, 110) and not sbit(i, 111) and not sbit(i, 112) and not sbit(i, 113)),
    ('lvid', 80, 4, freebits),
    *tags('lvid'),
]
