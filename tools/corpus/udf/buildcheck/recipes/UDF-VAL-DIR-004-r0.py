CASE = 'UDF-VAL-DIR-004'; ROUTE = 0
# base: UDF-VAL-DIR-002-r0 (file1 and dir1 in the root, in-ICB)
# the editor's set reseals only the file entry, not a FID embedded in it, so the record edits are made in HOST
def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):     # CRC and tag checksum recomputed
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def blk(i, n): return i.block(i.pstart(0) + n)            # block n of partition 0
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim over blocks no locator reaches (2: it holds)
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
'''
CHECKS = [
    ('fid:/file1', 18, 1, 0x04),
    *sealed('fid:/file1'),
    *sealed('fe:/'),
    ('fid:/dir1', 18, 1, 2),
    ('fe:/file1', 27, 1, 5),
    ('fid:/file1', 20, 4, ('ne', 0)),                # icb left as written
    ('fe:/file1', 48, 2, 1),
]
