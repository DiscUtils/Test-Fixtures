# base: fresh image, block size left at the default (512), /f of 1536 bytes of A. The values depend on the base (serial,
# location, block numbers), so HOST makes all the record's edits as raw bytes at its offsets
CASE = 'UDF-EA-011'; ROUTE = 0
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
d[o + 212:o + 220] = bytes(d[o + 176:o + 184])
eahd(o + 176, u(o + 2, 2), u(o + 6, 2), u(o + 12), 24, 36)
struct.pack_into('<IB3xI', d, o + 200, 2048, 1, 12)
struct.pack_into('<I', d, o + 168, 36)
struct.pack_into('<H', d, o + 10, 204)
retag(o)
open('img.img', 'wb').write(d)
EOF
'''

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
CHECKS = [('fe:/f', 0, 2, 261), ('fe:/f', 168, 4, 36), ('fe:/f', 172, 4, 8), ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 1536), ('fe:/f', 10, 2, 204), ('fe:/f', 212, 4, 1536), ('data:/f', 0, 1536, b'A' * 1536),
    ('fe:/f', 176, 2, 262), ('fe:/f', 176 + 2, 2, lambda i: le(i.get('fe:/f'), 2, 2)),
    ('fe:/f', 176 + 6, 2, lambda i: le(i.get('fe:/f'), 6, 2)), ('fe:/f', 176 + 10, 2, 8),
    ('fe:/f', 176 + 12, 4, lambda i: le(i.get('fe:/f'), 12, 4)), ('fe:/f', 176 + 16, 4, 24),
    ('fe:/f', 176 + 20, 4, 36),
    ('fe:/f', 200, 4, 2048), ('fe:/f', 204, 1, 1), ('fe:/f', 205, 3, bytes(3)), ('fe:/f', 208, 4, 12)]
CHECKS += tagged('fe:/f') + tagged('fe:/f', 176)
