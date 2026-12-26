CASE = 'UDF-FID-012'; ROUTE = 0
# base: UDF-FID-011 (its route 0, built here: no recipe for it in recipes/), then the record edit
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
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
# the base needs a Linux 7.3 rw mount: run in the VM with the image as its disk
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; touch /mnt/a; sync; umount /mnt'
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
assert le(root + 34, 2) & 7 == 0, 'root does not use short_ad'
ad = data_at(root)
blk_o = pb(le(ad + 4))
a = blk_o + 40
assert le(a, 2) == 257 and le(root + 56, 8) == 80, 'stream is not parent FID + FID a'
# UDF-FID-011 edits (L_IU 32)
put(ad, 112); put(root + 56, 112, 8)
put(blk_o + 50, 56, 2); put(blk_o + 76, 32, 2)
d[blk_o + 78:blk_o + 110] = bytes(32)
d[blk_o + 110:blk_o + 112] = b'\x08a'
# UDF-FID-012 edit
d[blk_o + 78:blk_o + 110] = b'\xa5' * 32
seal(a); seal(root)
save()
PYEOF
'''
CHECKS = [
    ('fid:/a', 36, 2, 32),                     # L_IU
    ('fid:/a', 38, 32, b'\xa5' * 32),
    ('fid:/a', 19, 1, 2),
    ('fid:/a', 70, 2, b'\x08a'),
    ('fid:/a', 10, 2, 56),
    ('fidpos:/a', 0, 8, 40),
    ('fe:/', 0, 2, 261),
    ('fe:/', 56, 8, 112),
    ('ad:/:0', 0, 4, 112),
    *sealed('fid:/a'),
    *sealed('fe:/'),
]
