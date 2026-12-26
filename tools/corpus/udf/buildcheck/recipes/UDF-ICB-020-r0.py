CASE = 'UDF-ICB-020'; ROUTE = 0
# base: UDF-ICB-010 (mkudffs --strategy=4096) with an empty /f; X1..X1024 are free pairs after the last used block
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

def chain(i):
    n, hops = le(i.get('fid:/f')[24:28]), 0
    while hops <= 1100:
        e = blk(i, n)
        if not (le(e[0:2]) in (261, 266) and good(e) and le(e[12:16]) == n):
            return (hops, -1)
        if le(e[20:22]) != 4096:
            return (hops, le(e[20:22]))
        ie = blk(i, n + 1)
        if not (le(ie[0:2]) == 259 and good(ie) and le(ie[12:16]) == n + 1 and le(ie[36:40]) == i.bs and le(ie[44:46]) == 0):
            return (hops, -2)
        n, hops = le(ie[40:44]), hops + 1
    return (hops, -3)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --strategy=4096 img.img
# the base needs a Linux 7.3 rw mount: run in the VM with the image as its disk
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; touch /mnt/f; sync; umount /mnt'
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
PS, L = le(pd + 188), le(pd + 192)      # P is the block of /f below
def pb(n): return (PS + n) * bs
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
a = data_at(root); end = a + le(root + 56)
P = None
while a < end:
    lfi, liu = d[a + 19], le(a + 36, 2)
    if d[a + 39 + liu:a + 38 + liu + lfi] == b'f': P = le(a + 24)
    a += (38 + lfi + liu + 3) & ~3
assert isfree(P + 1) and not any(d[pb(P + 1):pb(P + 2)]), 'P+1 is not free and blank'
first = max(after_used(), P + 2)
X = [first + 2 * k for k in range(1024)]
assert X[-1] + 1 < L and all(isfree(x) and isfree(x + 1) and not any(d[pb(x):pb(x + 2)]) for x in X)
def ind(n, to):
    o = pb(n)
    for off, size, v in ((0, 2, 259), (2, 2, 3), (10, 2, 36), (12, 4, n), (20, 2, 4096), (36, 4, bs), (40, 4, to), (44, 2, 0)):
        put(o + off, v, size)
    seal(o)
put(entry(P) + 20, 4096, 2); seal(pb(P))
ind(P + 1, X[0])
for k, x in enumerate(X):
    copy(P, x); put(pb(x) + 12, x)
    put(pb(x) + 20, 4096 if k < 1023 else 4, 2)
    seal(pb(x))
    if k < 1023: ind(x + 1, X[k + 1])
save()
PYEOF
'''
CHECKS = [
    ('fe:/f', 20, 2, 4096),
    *sealed('fe:/f'),
    holds(lambda i: chain(i) == (1024, 4)),     # 1024 redirects, the last entry strategy 4
]
