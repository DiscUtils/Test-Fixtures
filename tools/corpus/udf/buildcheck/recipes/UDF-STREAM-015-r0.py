CASE = 'UDF-STREAM-015'; ROUTE = 0
# base UDF-STREAM-011 (its recipe's HOST). HOST writes the renamed FID with its own tag recomputed (the editor retags only
# the containing file entry); EDITS repeat the record's bytes and recompute that entry
HOST = r'''
$MKUDFFS --new-file --media-type=cdrw --udfrev=0x0201 img.img 4096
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
f = fsd()
x = u(f, 468)
sd = blk(PS + x)
assert u(sd, 34, 2) & 7 == 3 and u(sd, 208) == 0
o = 216 + 40
fid = sd[o:o + 68]
assert bytes(fid[39:65]) == b'*UDF Non-Allocatable Space' and fid[19] == 27 and u(fid, 36, 2) == 0
fid[19] = 12
fid[36:38] = bytes((16, 0))
fid[38:54] = bytes(16)
fid[54:66] = b'\x08*UDF NT ACL'
fid[10:12] = bytes((52, 0))
put((PS + x) * BS + o, retag(fid))
F.close()
PY
'''
EDITS = [
    {'structure': 'fileIdentDesc of the NAS FID in directory P', 'field': 'lengthFileIdent', 'offset': 275, 'size': 1, 'value': 12, 'at': 'sysstreams'},
    {'structure': 'fileIdentDesc of the NAS FID in directory P', 'field': 'lengthOfImpUse', 'offset': 292, 'size': 2, 'value': 16, 'at': 'sysstreams'},
    {'structure': 'fileIdentDesc of the NAS FID in directory P', 'field': 'impUse (record offset 78 of the data)', 'offset': 294, 'size': 16, 'value': b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'sysstreams'},
    {'structure': 'fileIdentDesc of the NAS FID in directory P', 'field': 'fileIdent (record offset 94 of the data)', 'offset': 310, 'size': 12, 'value': b'\x08*UDF NT ACL', 'at': 'sysstreams'},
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

NAME = '*UDF NT ACL'

def sd(i):
    return i.entry(u(i.fsd(), 472, 2), u(i.fsd(), 468))
def new(i):
    return i.fid_in(sd(i), u(i.fsd(), 472, 2), NAME)
CHECKS = [
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    holds(lambda i: len(new(i)[1]) == 68 and new(i)[1][19] == 12 and u(new(i)[1], 36, 2) == 16),
    holds(lambda i: new(i)[1][54:66] == b'\x08*UDF NT ACL'),
    holds(lambda i: not any(new(i)[1][66:68]) and not any(new(i)[1][38:54])),
    holds(lambda i: u(new(i)[1], 10, 2) == 52 and whole(new(i)[1])),
    holds(lambda i: whole(sd(i))),
]
