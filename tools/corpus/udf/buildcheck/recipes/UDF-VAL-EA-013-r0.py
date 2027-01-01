CASE = 'UDF-VAL-EA-013'; ROUTE = 0
# base UDF-VAL-EA-002, built here from its record
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop,rw,noadinicb,shortad img.img /mnt
head -c 1536 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
python3 -I - <<'PYEOF'
import struct
NAME = 'img.img'
d = bytearray(open(NAME, 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
    d[o:o + len(v)] = v
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, at=16):
    a = 256 * BS
    n, loc = le(a + at) // BS, le(a + at + 4)
    return next(b * BS for b in range(loc, loc + n) if le(b * BS, 2) == t)
def P(n): return (le(vds(5) + 188) + n) * BS
def LVID(): return le(vds(6) + 436) * BS
def rootfe(): return P(le(P(le(vds(6) + 252)) + 404))
def save(name=NAME): open(name, 'wb').write(d)
def find(name):
    r = rootfe()
    h = 216 if le(r, 2) == 266 else 176
    lea, lad = le(r + h - 8), le(r + h - 4)
    area = bytes(d[r + h + lea:r + h + lea + lad])
    if le(r + 34, 2) & 7 != 3:
        step = 8 if le(r + 34, 2) & 7 == 0 else 16
        area = b''.join(bytes(d[P(int.from_bytes(area[i + 4:i + 8], 'little')):][:int.from_bytes(area[i:i + 4], 'little') & 0x3FFFFFFF])
                        for i in range(0, len(area), step))
    o = 0
    while o + 38 <= len(area):
        lfi, liu = area[o + 19], int.from_bytes(area[o + 36:o + 38], 'little')
        if area[o + 38 + liu + 1:o + 38 + liu + lfi] == name and not area[o + 18] & 4:
            lbn = int.from_bytes(area[o + 24:o + 28], 'little')
            return P(lbn), lbn
        o += (38 + lfi + liu + 3) & ~3
    raise SystemExit('no file')
f, fl = find(b'f')
h = 176
assert le(f, 2) == 261 and le(f + h - 8) == 0 and le(f + h - 4) == 8, 'base file entry differs from the record'
sad = bytes(d[f + h:f + h + 8])
d[f + h:f + h + 24] = bytes(24)
put(f + h + 24, sad)
e = f + h
put(e, 262, 2); put(e + 2, le(f + 2, 2), 2); put(e + 6, le(f + 6, 2), 2); put(e + 10, 8, 2); put(e + 12, fl)
put(e + 16, 24); put(e + 20, 24)
retag(e)
put(f + h - 8, 24); put(f + 10, h + 16, 2)
retag(f)
sad = bytes(d[f + 200:f + 208])
put(f + 328, sad)
put(f + 168, 152); put(e + 16, 56); put(e + 20, 104)
put(f + 200, bytes.fromhex('0500000001000000200000000c00000001000000'))
put(f + 220, bytes.fromhex('0000e807060f0c1e00000000'))
put(f + 232, bytes.fromhex('00080000010000003000000000000000002a636f7270757320696d700000000000000000000000000000000000000000'))
put(f + 280, bytes.fromhex('00000100010000003000000000000000002a636f72707573206170700000000000000000000000000000000000000000'))
retag(e)
put(f + 10, 320, 2)
retag(f)
save()
PYEOF
'''
CHECKS = [('fe:/f', 0, 2, 261), ('fe:/f', 168, 4, 152), ('fe:/f', 172, 4, 8), ('fe:/f', 34, 2, ('mask', 7, 0)),
          ('fe:/f', 176, 2, 262), ('fe:/f', 186, 2, 8), ('fe:/f', 188, 4, lambda i: le(i.get('fid:/f'), 24)),
          ('fe:/f', 192, 4, 56), ('fe:/f', 196, 4, 104), ('fe:/f', 56, 8, 1536), ('data:/f', 0, 1536, b'A' * 1536),
          sealed('fe:/f'), sealed('fe:/f', 176)]
CHECKS += [('fe:/f', 10, 2, 320), ('fe:/f', 200, 20, bytes.fromhex('0500000001000000200000000c00000001000000')), ('fe:/f', 220, 12, bytes.fromhex('0000e807060f0c1e00000000')),
           ('fe:/f', 232, 48, bytes.fromhex('00080000010000003000000000000000002a636f7270757320696d700000000000000000000000000000000000000000')), ('fe:/f', 280, 48, bytes.fromhex('00000100010000003000000000000000002a636f72707573206170700000000000000000000000000000000000000000')), ('nads:/f', 0, 4, 1), ('fe:/f', 328, 4, 1536)]
