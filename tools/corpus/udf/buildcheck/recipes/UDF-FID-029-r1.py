CASE = 'UDF-FID-029'; ROUTE = 1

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
# base UDF-FID-006 route 0 (recipes/UDF-FID-006-r0.py); the FID lies inside the root file entry, which the editor
# does not reseal as a FID: the record's four edits as raw bytes at FID offsets 20, 24, 28, 30, both CRCs recomputed
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
# the base needs a Linux 7.3 rw mount: run in the VM with the image as its disk
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; touch /mnt/file1; mkdir /mnt/dir1; sync; umount /mnt'
python3 -I - <<'PYEOF'
import struct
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
bs = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(ident, at=16):
    a = 256 * bs
    n, loc = le(a + at) // bs, le(a + at + 4)
    return next(b * bs for b in range(loc, loc + n) if le(b * bs, 2) == ident)
pd, lvd = vds(5), vds(6)
P, L = le(pd + 188), le(pd + 192)
def pb(n): return (P + n) * bs
def fsd(): return pb(le(lvd + 252))
def rootlbn(): return le(fsd() + 404)
def entry(n):
    o = pb(n)
    assert le(o, 2) in (261, 266), 'no file entry at %d' % n
    return o
def data_at(o): h = 216 if le(o, 2) == 266 else 176; return o + h + le(o + h - 8)
def sbd(): return pb(le(pd + 68))
def isfree(n): return d[sbd() + 24 + n // 8] >> (n % 8) & 1
def after_used(): return max(n for n in range(L) if not isfree(n)) + 1
def lvid():
    n, loc = le(lvd + 432) // bs, le(lvd + 436)
    hit = None
    for b in range(loc, loc + n):
        if le(b * bs, 2) != 9: break
        hit = b
    return hit
def copy(src, dst): d[pb(dst):pb(dst) + bs] = d[pb(src):pb(src) + bs]
def save(): open('img.img', 'r+b').write(d)
root = entry(rootlbn())
assert le(root + 34, 2) & 7 == 3, 'root is not in-ICB'
def fids():
    o = data_at(root); end = o + le(root + 56)
    while o < end:
        lfi, liu = d[o + 19], le(o + 36, 2)
        yield bytes(d[o + 39 + liu:o + 38 + liu + lfi]).decode('latin-1'), o
        o += (38 + lfi + liu + 3) & ~3
for name, off, size, value in [('file1', 18, 1, 4)]:       # the record edits
    o = dict(fids())[name]
    put(o + off, value, size)
    seal(o)
seal(root)
save()
PYEOF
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
def seal(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
bs = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
a = 256 * bs
def vds(t):
    loc = le(a + 20)
    return next(b * bs for b in range(loc, loc + le(a + 16) // bs) if le(b * bs, 2) == t)
P = le(vds(5) + 188)
root = (P + le((P + le(vds(6) + 252)) * bs + 404)) * bs
h = 216 if le(root, 2) == 266 else 176
o = root + h + le(root + h - 8); end = o + le(root + 56, 8)
while o < end:
    lfi, liu = d[o + 19], le(o + 36, 2)
    if bytes(d[o + 39 + liu:o + 38 + liu + lfi]) == b'file1':
        break
    o += (38 + lfi + liu + 3) & ~3
else:
    raise SystemExit('no FID file1')
d[o + 20:o + 36] = bytes(16)    # icb length, block, partition, implementation use
seal(o)
seal(root)
open('img.img', 'wb').write(d)
XEOF
'''

CHECKS = [
    ('fid:/file1', 18, 1, 4),
    ('fid:/file1', 20, 4, 0),
    ('fid:/file1', 24, 4, 0),
    ('fid:/file1', 28, 2, 0),
    ('fid:/file1', 30, 6, 0),
    sealed('fid:/file1'),
    sealed('fe:/'),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('pd', 68, 4, 0),
    ('sbd', 0, 2, 264),
    ('fid:/dir1', 18, 1, 2),
]
