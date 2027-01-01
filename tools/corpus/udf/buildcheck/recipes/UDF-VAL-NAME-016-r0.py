# base: fresh image of mkudffs (no option), file axxc in the root. HOST writes the two bytes (FID bytes 40-41) and
# recomputes the FID tag and, the directory being in-ICB, the root file entry's
CASE = 'UDF-VAL-NAME-016'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
: >/mnt/axxc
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
p = d.find(bytes([8]) + b'axxc')
assert p > 0 and d.find(bytes([8]) + b'axxc', p + 1) < 0, 'the FID identifier is not found once'
o = p - 38
assert u(o, 2) == 257 and u(o + 36, 2) == 0, 'no FID with L_IU 0 there'
d[o + 40:o + 42] = b'//'
retag(o)
b = o // BS * BS
if b != o and u(b, 2) in (261, 266):
    retag(b)          # the directory's data is in its file entry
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
def fidsum(i):
    f = i.get('data:/')[40:]
    return (sum(f[:4]) + sum(f[5:16])) & 0xFF == f[4] and crc(f[16:16 + le(f, 10, 2)]) == le(f, 8, 2)
CHECKS = [('nfids:/', 0, 4, 2), ('data:/', 40 + 19, 1, 5), ('data:/', 40 + 36, 2, 0), ('data:/', 40 + 10, 2, 28),
    ('data:/', 40 + 38, 5, b'\x08a//c'), ('fe:/', 34, 2, ('mask', 7, 3)), holds(fidsum)] + tagged('fe:/')
