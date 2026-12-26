CASE = 'UDF-EA-043'; ROUTE = 0
# the FE form (record offset 168): base UDF-SYMLINK-001 made at --udfrev=0x0150, default adinicb.
# HOST moves the data and writes the EA header (its location and checksum depend on the image); EDITS set the rest
# OPEN: the EA header descVersion 2 (NSR02) and serial 0
HOST = r'''
# the base is made by the Linux driver: EDITS go with HOST only, so HOST boots the pinned kernel itself
cat >g.sh <<EOF
set -eu
mount -t devtmpfs dev /dev
mkdir -p /tmp/w; cd /tmp/w
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop img.img /mnt
ln -s target /mnt/link
sync; umount /mnt
sync; losetup -D
cp --sparse=always img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh "$PWD/g.sh"
cp --sparse=always job/img.img .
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
o, fid, n = child(b'link')
fe = blk(n)
assert u(fe, 0, 2) == 261 and u(fe, 34, 2) & 7 == 3 and u(fe, 168) == 0 and u(fe, 172) == 11 and u(fe, 10, 2) == 171
data = bytes(fe[176:187])
fe[200:211] = data
eahd = bytearray(24)
eahd[0:4] = struct.pack('<HH', 262, 2)
eahd[10:12] = struct.pack('<H', 8)
eahd[12:16] = fe[12:16]
eahd[16:24] = b'\xff' * 8
fe[176:200] = retag(eahd)
put(n * BS, fe)
F.close()
PY
'''
EDITS = [
    {'structure': 'fileEntry of /link', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 24, 'at': 'path:/link'},
    {'structure': 'allocation descriptors of /link', 'field': 'in-ICB bytes moved behind the EA space', 'offset': 200, 'size': 11, 'value': b'\x05\x07\x00\x00\x08target', 'at': 'path:/link'},
    {'structure': 'fileEntry of /link', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 195, 'at': 'path:/link'},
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
CHECKS = [
    ('fe:/link', 0, 2, 261),
    ('fe:/link', 27, 1, 12),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('fe:/link', 168, 4, 24),
    ('fe:/link', 172, 4, 11),
    ('fe:/link', 56, 8, 11),
    ('fe:/link', 10, 2, 195),
    ('fe:/link', 176, 2, 262),
    ('fe:/link', 178, 2, 2),
    ('fe:/link', 186, 2, 8),
    ('fe:/link', 188, 4, lambda i: i.get('fe:/link')[12:16]),
    ('fe:/link', 192, 8, b'\xff' * 8),
    holds(lambda i: whole(i.get('fe:/link')[176:200])),
    ('data:/link', 0, 11, b'\x05\x07\x00\x00\x08target'),
    ('fe:/link', 200, 11, b'\x05\x07\x00\x00\x08target'),
    *sealed('fe:/link'),
]
