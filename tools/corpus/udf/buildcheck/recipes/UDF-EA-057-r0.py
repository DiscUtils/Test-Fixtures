CASE = 'UDF-EA-057'; ROUTE = 0

def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b):
    n = le(b, 10, 2)
    return csum(b) == b[4] and 16 + n <= len(b) and crc(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)
def sealed(loc, at=0):      # tag checksum and descriptor CRC
    return holds(lambda i: good(i.get(loc)[at:]))
# base UDF-EA-003 (its recipe's HOST); the record's edits as raw bytes: moved bytes and copied tag fields depend on the base
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop,rw,shortad img.img /mnt
head -c 1536 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
python3 - <<'EOF'
import struct
d = bytearray(open('img.img', 'rb').read())
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def u(o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def tagok(o):
    return u(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
def cksum(o):
    d[o + 4] = 0
    d[o + 4] = sum(d[o:o + 16]) & 0xFF
def retag(o):
    struct.pack_into('<H', d, o + 8, crc(d[o + 16:o + 16 + u(o + 10, 2)]))
    cksum(o)
BS = next(u(o + 212) for o in range(0, len(d), 512) if u(o, 2) == 6 and tagok(o))
def blocks(ident):
    return [o for o in range(0, len(d), BS) if u(o, 2) == ident and tagok(o)]
def fe(ident, ftype=5):
    f = [o for o in blocks(ident) if d[o + 27] == ftype]
    assert len(f) == 1, 'file entries %d of type %d: %d' % (ident, ftype, len(f))
    return f[0]
def pstart():
    return u(blocks(5)[0] + 188)
def eahd(h, version, serial, loc, impl, app):
    struct.pack_into('<HHBBHHHI', d, h, 262, version, 0, 0, serial, 0, 8, loc)
    struct.pack_into('<II', d, h + 16, impl, app)
    retag(h)
def vatfe():
    return max(o for o in blocks(261) + blocks(266) if d[o + 27] in (0, 248))
o = fe(261)
assert u(o + 168) == 0 and u(o + 172) == 8, 'base: L_EA 0, L_AD 8 (one short_ad)'
d[o + 200:o + 208] = bytes(d[o + 176:o + 184])
eahd(o + 176, u(o + 2, 2), u(o + 6, 2), u(o + 12), 24, 24)
struct.pack_into('<I', d, o + 168, 24)
struct.pack_into('<H', d, o + 10, 192)
retag(o)
open('img.img', 'wb').write(d)
EOF
python3 -I - <<'XEOF'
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
def tagok(o): return le(o, 2) != 0 and (sum(d[o:o + 16]) - d[o + 4]) & 0xFF == d[o + 4]
BS = next(le(o + 212) for o in range(0, len(d), 512) if le(o, 2) == 6 and tagok(o))
def fe(ftype):
    f = [o for o in range(0, len(d), BS) if le(o, 2) == 261 and tagok(o) and d[o + 27] == ftype]
    assert len(f) == 1, 'file entries of type %d: %d' % (ftype, len(f))
    return f[0]
def impl(a, alen, iulen, ident, body):
    put(a, 2048); d[a + 4] = 1; d[a + 5:a + 8] = bytes(3); put(a + 8, alen); put(a + 12, iulen)
    d[a + 16:a + 48] = bytes.fromhex(ident); d[a + 48:a + alen] = body + bytes(alen - 48 - len(body))
root, f = fe(4), fe(5)
assert le(root + 168) == 0 and le(root + 172) == 80 and le(f + 168) == 24, 'base differs from the record'
fids = bytes(d[root + 176:root + 256]); d[root + 308:root + 388] = fids
put(root + 168, 132)
h = root + 176
d[h:h + 24] = bytes(24)
put(h, 262, 2); put(h + 2, le(root + 2, 2), 2); d[h + 5] = 0; put(h + 6, le(root + 6, 2), 2); put(h + 10, 8, 2)
put(h + 12, le(root + 12)); put(h + 16, 24); put(h + 20, 132); seal(h)
impl(h + 24, 108, 58, '002a554446204d616320566f6c756d65496e666f000000005001030000000000', bytes.fromhex('6107'))
put(root + 10, 372, 2); seal(root)
ad = bytes(d[f + 200:f + 208]); d[f + 296:f + 304] = ad
put(f + 168, 120)
h = f + 176
put(h + 16, 24); put(h + 20, 120); seal(h)
impl(h + 24, 96, 48, '002a554446204d61632046696e646572496e666f000000005001030000000000', bytes.fromhex('2b07'))
put(f + 10, 288, 2); seal(f)
open('img.img', 'wb').write(d)
XEOF
'''

CHECKS = [
    ('fe:/', 168, 4, 132),
    ('fe:/', 172, 4, 80),
    ('fe:/', 56, 8, 80),
    ('fe:/', 10, 2, 372),
    ('fe:/', 176, 2, 262),
    ('fe:/', 178, 2, lambda i: le(i.get('fe:/'), 2, 2)),
    ('fe:/', 182, 2, lambda i: le(i.get('fe:/'), 6, 2)),
    ('fe:/', 186, 2, 8),
    ('fe:/', 188, 4, lambda i: le(i.get('fe:/'), 12, 4)),
    ('fe:/', 192, 4, 24),
    ('fe:/', 196, 4, 132),
    ('fe:/', 308, 2, 257),
    ('nfids:/', 0, 4, 2),
    ('fid:/f', 12, 4, lambda i: le(i.get('fe:/'), 12, 4)),
    sealed('fe:/'),
    sealed('fe:/', 176),
    ('fe:/f', 168, 4, 120),
    ('fe:/f', 10, 2, 288),
    ('fe:/f', 192, 4, 24),
    ('fe:/f', 196, 4, 120),
    ('fe:/f', 186, 2, 8),
    ('fe:/f', 172, 4, 8),
    ('fe:/f', 296, 4, 1536),
    ('data:/f', 0, 1536, b'A' * 1536),
    sealed('fe:/f'),
    sealed('fe:/f', 176),
    ('fe:/', 200, 4, 2048),
    ('fe:/', 204, 1, 1),
    ('fe:/', 205, 3, 0),
    ('fe:/', 208, 4, 108),
    ('fe:/', 212, 4, 58),
    ('fe:/', 216, 32, bytes.fromhex('002a554446204d616320566f6c756d65496e666f000000005001030000000000')),
    ('fe:/', 248, 2, bytes.fromhex('6107')),
    ('fe:/', 250, 58, bytes(58)),
    ('fe:/', 248, 2, lambda i, loc='fe:/': sum(i.get(loc)[200:248]) & 0xFFFF),
    ('fe:/f', 200, 4, 2048),
    ('fe:/f', 204, 1, 1),
    ('fe:/f', 205, 3, 0),
    ('fe:/f', 208, 4, 96),
    ('fe:/f', 212, 4, 48),
    ('fe:/f', 216, 32, bytes.fromhex('002a554446204d61632046696e646572496e666f000000005001030000000000')),
    ('fe:/f', 248, 2, bytes.fromhex('2b07')),
    ('fe:/f', 250, 46, bytes(46)),
    ('fe:/f', 248, 2, lambda i, loc='fe:/f': sum(i.get(loc)[200:248]) & 0xFFFF),
]
