# base: fresh image, block size left at the default (512), /f of 1536 bytes of A. B = partition length - 8 (chosen), not
# marked used in the space bitmap. HOST makes the block copy and all edits (their values depend on the base)
CASE = 'UDF-EA-007'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
mount -t udf -o loop,rw img.img /mnt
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
o = fe(266)
B = u(blocks(5)[0] + 192) - 8            # chosen: a free block of partition 0 near its end
b = (pstart() + B) * BS
assert d[b:b + BS] == bytes(BS), 'block B is used'
d[b:b + BS] = d[o:o + BS]
d[b + 27] = 8
struct.pack_into('<I', d, b + 12, B)
struct.pack_into('<H', d, b + 34, u(b + 34, 2) & ~7 | 3)
struct.pack_into('<Q', d, b + 56, 24)
struct.pack_into('<QQ', d, b + 64, 24, 0)
struct.pack_into('<II', d, b + 208, 0, 24)
d[b + 216:b + BS] = bytes(BS - 216)
eahd(b + 216, u(b + 2, 2), u(b + 6, 2), B, 24, 24)
struct.pack_into('<H', d, b + 10, 224)
retag(b)
struct.pack_into('<IIH6x', d, o + 136, BS, B, 0)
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
CHECKS = [('fe:/f', 0, 2, 266), ('fe:/f', 56, 8, 1536), ('data:/f', 0, 1536, b'A' * 1536), ('fe:/f', 208, 4, 0),
    ('fe:/f', 136, 4, 512), ('fe:/f', 136 + 4, 4, lambda i: le(i.get('pd'), 192) - 8), ('fe:/f', 136 + 8, 8, 0)]
def copy(i):
    return i.pblock(0, le(i.get('fe:/f'), 136 + 4))
def c(o, n, v):
    return holds(lambda i: copy(i)[o:o + n] == (v(i) if callable(v) else v.to_bytes(n, 'little')))
CHECKS += [c(0, 2, 266), c(27, 1, 8), c(12, 4, lambda i: i.get('fe:/f')[136 + 4:136 + 8]),
    holds(lambda i: le(copy(i), 34, 2) & 7 == 3), c(56, 8, 24), c(64, 8, 24), c(72, 8, 0), c(208, 4, 0), c(208 + 4, 4, 24),
    c(10, 2, 224), c(216, 2, 262), c(216 + 2, 2, lambda i: copy(i)[2:4]), c(216 + 6, 2, lambda i: copy(i)[6:8]),
    c(216 + 10, 2, 8), c(216 + 12, 4, lambda i: copy(i)[12:16]), c(216 + 16, 4, 24), c(216 + 20, 4, 24)]
def sumok(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and crc(b[16:16 + le(b, 10, 2)]) == le(b, 8, 2)
CHECKS += [holds(lambda i: sumok(copy(i))), holds(lambda i: sumok(copy(i)[216:]))] + tagged('fe:/f')
