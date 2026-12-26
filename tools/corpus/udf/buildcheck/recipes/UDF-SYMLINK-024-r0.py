CASE = 'UDF-SYMLINK-024'; ROUTE = 0
# base: the extent form of UDF-SYMLINK-001, 2048-byte blocks, noadinicb,shortad
# F = partition block 1000 (the builder's free block); HOST marks it used in the space bitmap (not an edit of the record's list)
HOST = r'''
# the base is made by the Linux driver: EDITS go with HOST only, so HOST boots the pinned kernel itself
cat >g.sh <<EOF
set -eu
mount -t devtmpfs dev /dev
mkdir -p /tmp/w; cd /tmp/w
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --udfrev=0x0201 img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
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
assert u(fe, 34, 2) & 7 == 0 and u(fe, 212) == 8 and u(fe, 216) == 11 and u(fe, 10, 2) == 208
F_ = 1000
assert not any(blk(PS + F_))
pd = vds(5)
sbn = PS + u(pd, 68)
sb = blk(sbn)
assert u(sb, 0, 2) == 264 and sb[24 + F_ // 8] >> (F_ % 8) & 1, 'block F is not free'
sb[24 + F_ // 8] &= ~(1 << (F_ % 8)) & 255
put(sbn * BS, retag(sb))
F.close()
PY
'''
EDITS = [
    {'structure': 'short_ads of the file entry of /link', 'field': 'first extLength', 'offset': 216, 'size': 4, 'value': 2048, 'at': 'path:/link'},
    {'structure': 'short_ads of the file entry of /link', 'field': 'second extLength', 'offset': 224, 'size': 4, 'value': 2048, 'at': 'path:/link'},
    {'structure': 'short_ads of the file entry of /link', 'field': 'second extPosition', 'offset': 228, 'size': 4, 'value': 1000, 'at': 'path:/link'},
    {'structure': 'extendedFileEntry of /link', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 16, 'at': 'path:/link'},
    {'structure': 'extendedFileEntry of /link', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 216, 'at': 'path:/link'},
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
    ('fe:/link', 0, 2, 266),
    ('fe:/link', 27, 1, 12),
    ('fe:/link', 34, 2, ('mask', 7, 0)),
    ('fe:/link', 208, 4, 0),
    ('fe:/link', 56, 8, 11),
    ('fe:/link', 212, 4, 16),
    ('fe:/link', 10, 2, 216),
    ('nads:/link', 0, 4, 2),
    ('ad:/link:0', 0, 4, 2048),
    ('ad:/link:1', 0, 4, 2048),
    ('ad:/link:1', 4, 4, 1000),
    ('data:/link', 0, 11, b'\x05\x07\x00\x00\x08target'),
    ('sbd', 149, 1, ('mask', 1, 0)),
    *sealed('fe:/link'),
    *sealed('sbd'),
]
