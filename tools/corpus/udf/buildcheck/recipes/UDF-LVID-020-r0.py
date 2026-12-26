CASE = 'UDF-LVID-020'; ROUTE = 0
# base UDF-REV-001 (the HOST of its recipe)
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
$MKUDFFS --udfrev=0x0102 --new-file img.img 4096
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
v = LVID()
assert le(v + 72) == 1
put(v + 128, 0x0102, 2); put(v + 130, 0x0201, 2); put(v + 132, 0x0102, 2)
retag(v)
save()
PYEOF
# the scenario's action, on a copy: mount rw, create one file, unmount
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
cp "$PWD/img.img" /tmp/after.img
mount -t udf -o loop,rw /tmp/after.img /mnt
echo x >/mnt/f; sync; umount /mnt
cp /tmp/after.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/after.img .; rm -rf job g.sh
'''
CHECKS = [('lvidiu', 40, 2, 0x0102), ('lvidiu', 42, 2, 0x0201), ('lvidiu', 44, 2, 0x0102), sealed('lvid'),
          ('after!lvidiu', 40, 2, 0x0201), ('after!lvidiu', 42, 2, 0x0201), ('after!lvidiu', 44, 2, 0x0201),
          ('after!lvidiu', 32, 4, 1), ('after!lvid', 28, 4, 1)]
# NOT CHECKED the UNIX/Linux identSuffix udf_close_lvid writes (value not given)
