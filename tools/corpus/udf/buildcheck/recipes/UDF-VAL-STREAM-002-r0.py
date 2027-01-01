CASE = 'UDF-VAL-STREAM-002'; ROUTE = 0
# base UDF-VAL-STREAM-001 (itself a field edit on mkudffs --udfrev=0x0201): HOST makes it, then writes what only the image
# knows: the new FID (serial, locations) and the stream file entry. EDITS cannot express the FID (dynamic bytes).
# OPEN: block Y (chosen 100, partition relative), block X copied (the stream directory entry), the new entry's lengths (0),
# the FID unique ID (0); HOST marks Y used in the bitmap and lowers the free count
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
python3 -I - <<'PY'
import struct
F = open('img.img', 'r+b')
def u(b, o, n=4): return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def rd(off, n):
    F.seek(off); return bytearray(F.read(n))
def blk(n): return rd(n * BS, BS)
def put(off, data):
    F.seek(off); F.write(bytes(data))
def retag(b):
    b[8:10] = struct.pack('<H', crc(b[16:16 + u(b, 10, 2)])); b[4] = 0; b[4] = sum(b[:16]) & 255
    return b
for BS in (512, 1024, 2048, 4096):
    a = blk(256)
    if len(a) == BS and u(a, 0, 2) == 2 and u(a, 12) == 256:
        break
def vds(tag):
    for n in range(16):
        b = blk(u(a, 20) + n)
        if u(b, 0, 2) == tag:
            return b
    raise SystemExit('no descriptor %d' % tag)
PS = u(vds(5), 188)
def fsd(): return blk(PS + u(vds(6), 252))

def rootfe():
    n = PS + u(fsd(), 404)
    return n, blk(n)
def child(name):
    """(offset of the FID in the root's data, FID, block of its file entry)"""
    n, fe = rootfe()
    base = 216 if u(fe, 0, 2) == 266 else 176
    assert u(fe, 34, 2) & 7 == 3, 'the root directory is not in its file entry'
    d = fe[base + u(fe, base - 8):][:u(fe, base - 4)]
    o = 0
    while o + 38 <= len(d):
        lfi, liu = d[o + 19], u(d, o + 36, 2)
        size = (38 + lfi + liu + 3) & ~3
        if bytes(d[o + 39 + liu:o + 38 + liu + lfi]) == name:
            return o, bytearray(d[o:o + size]), PS + u(d, o + 24)
        o += size
    raise SystemExit('no FID %r' % name)
f = fsd()
rn, root = rootfe()
root[152:162] = f[464:474]              # the base's edit: root streamDirectoryICB = the file set's
put(rn * BS, retag(root))
x = u(f, 468)
sd = blk(PS + x)
assert u(sd, 0, 2) == 266 and u(sd, 34, 2) & 7 == 3 and u(sd, 208) == 0 and u(sd, 56, 8) == 40 and u(sd, 212) == 40
Y = 100
assert not any(blk(PS + Y))
new = bytearray(sd[:216]) + bytes(BS - 216)
new[12:16] = struct.pack('<I', Y)
new[27] = 5
new[34:36] = struct.pack('<H', 0x2003)
new[56:72] = bytes(16)
new[212:216] = bytes(4)
new[10:12] = struct.pack('<H', 200)
put((PS + Y) * BS, retag(new))
name = b'\x08*UDF Macintosh Resource Fork'
fid = bytearray(68)
fid[0:2] = struct.pack('<H', 257)
fid[2:4] = sd[216 + 2:216 + 4]          # version and serial as the parent FID's
fid[6:8] = sd[216 + 6:216 + 8]
fid[10:12] = struct.pack('<H', 52)
fid[12:16] = sd[216 + 12:216 + 16]
fid[16:18] = struct.pack('<H', 1)
fid[19] = len(name)
fid[20:30] = struct.pack('<IIH', BS, Y, 0)
fid[38:38 + len(name)] = name
put((PS + x) * BS + 256, retag(fid))
pd = vds(5)
sbn = PS + u(pd, 68)
sb = blk(sbn)
assert u(sb, 0, 2) == 264 and sb[36] & 0x10, 'block Y is not free'
sb[36] &= ~0x10 & 255
put(sbn * BS, retag(sb))
lbn = u(vds(6), 436)
while u(blk(lbn + 1), 0, 2) == 9:
    lbn += 1
lv = blk(lbn)
lv[80:84] = struct.pack('<I', u(lv, 80) - 1)
put(lbn * BS, retag(lv))
F.close()
PY
'''
EDITS = [
    {'structure': 'extendedFileEntry of the stream directory of /', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 108, 'at': 'streams:/'},
    {'structure': 'extendedFileEntry of the stream directory of /', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 108, 'at': 'streams:/'},
    {'structure': 'extendedFileEntry of the stream directory of /', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 108, 'at': 'streams:/'},
    {'structure': 'extendedFileEntry of the stream directory of /', 'field': 'descTag.descCRCLength (needed for the recomputed CRC to cover the new FID; not listed)', 'offset': 10, 'size': 2, 'value': 308, 'at': 'streams:/'},
]
CHECKSUM = 'recompute'

def u(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def cks(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):
    """tag checksum and CRC of the descriptor hold"""
    return [(loc, 4, 1, lambda i: cks(i.get(loc))), (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + u(i.get(loc), 10, 2)]))]
def holds(cond):
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])

def sd(i):
    return i.entry(u(i.fsd(), 472, 2), u(i.fsd(), 468))
def new(i):
    return i.fid_in(sd(i), u(i.fsd(), 472, 2), '*UDF Macintosh Resource Fork')
def tgt(i):
    f = new(i)[1]
    return i.entry(u(f, 28, 2), u(f, 24))
CHECKS = [
    ('fe:/', 152, 10, lambda i: i.fsd()[464:474]),
    *sealed('fe:/'),
    holds(lambda i: u(sd(i), 56, 8) == 108 and u(sd(i), 212) == 108 and u(sd(i), 34, 2) & 7 == 3 and whole(sd(i))),
    holds(lambda i: new(i)[0] == 40 and len(new(i)[1]) == 68 and new(i)[1][18] == 0 and new(i)[1][19] == 29 and u(new(i)[1], 36, 2) == 0),
    holds(lambda i: new(i)[1][38:67] == b'\x08*UDF Macintosh Resource Fork' and whole(new(i)[1])),
    holds(lambda i: tgt(i)[27] == 5 and u(tgt(i), 34, 2) == 0x2003 and whole(tgt(i))),
]
def freecount(i):          # the bitmap spans blocks at 512 bytes
    n, at = u(i.get('sbd'), 16), u(i.get('pd'), 68)
    b = b''.join(i.pblock(0, at + k) for k in range((24 + (n + 7) // 8 + i.bs - 1) // i.bs))
    return sum(b[24 + x // 8] >> (x % 8) & 1 for x in range(n))
CHECKS += [
    holds(lambda i: u(sd(i), 64, 8) == 108 and u(sd(i), 10, 2) == 308),
    holds(lambda i: u(tgt(i), 56, 8) == 0 and u(tgt(i), 64, 8) == 0 and u(tgt(i), 212) == 0 and u(tgt(i), 10, 2) == 200),
    ('sbd', 36, 1, ('mask', 0x10, 0)), *sealed('sbd'),
    ('lvid', 80, 4, lambda i: freecount(i)), *sealed('lvid'),
]
