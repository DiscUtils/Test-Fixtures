CASE = 'UDF-AD-048'; ROUTE = 0
# A GUEST: /f must be written through a rw mount, then patched; so no EDITS (the values depend on the base).
# The route as written has no --packetlen (UDF-PMAP-006 passes --packetlen=32 at revision 2.01).
# DOUBT the record says packet length 32 at revision 1.50 without --packetlen; the pmap:0 check shows it.
# NOT CHECKED that block 64..95 are free in the bitmap (the edits do not mark them).
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def sealed(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def good(loc):
    return ok(lambda i: sealed(i.get(loc)))
def pst(i):
    return le(i.get('pd'), 188)
def pb(i, n):
    """block n of the (type 1) partition"""
    return i.block(pst(i) + n)
def seq(i, reserve=False):
    """[(block, descriptor)] of a volume descriptor sequence, up to the terminator"""
    a, out = i.avdp(), []
    n = le(a, 28 if reserve else 20)
    while len(out) < 16:
        b = i.block(n)
        out.append((n, b))
        if le(b, 0, 2) in (0, 8):
            break
        n += 1
    return out
GUEST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --spartable --blocksize=512 --udfrev=0x0150 img.img
mount -t udf -o loop img.img /mnt
head -c 1024 /dev/zero | tr '\0' F >/mnt/f; sync; umount /mnt
python3 -I - <<'EOF'
def le(o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
    d[o:o + len(v)] = v
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc16(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
f = open('img.img', 'r+b'); d = bytearray(f.read())
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, reserve=False):
    n = le(256 * BS + (28 if reserve else 20))
    for n in range(n, n + 16):
        if le(n * BS, 2) == t:
            return n * BS
    raise SystemExit('no descriptor %d' % t)
def P(n):
    return (le(vds(5) + 188) + n) * BS
def LVID():
    return le(vds(6) + 436) * BS
def done():
    f.seek(0); f.write(d); f.close()
S = le(vds(5) + 188)
root = P(le(P(le(vds(6) + 252)) + 404))
base = 176 + le(root + 168)
p, end, fe = root + base, root + base + le(root + 172), None
while p + 38 <= end:
    liu, lfi = le(p + 36, 2), d[p + 19]
    if lfi and bytes(d[p + 39 + liu:p + 38 + liu + lfi]) == b'f':
        fe = P(le(p + 24))
    p += (38 + lfi + liu + 3) & ~3
assert fe and le(fe, 2) == 261 and le(fe + 168) == 0 and le(fe + 172) == 16, 'base /f is not as the record says'
# UDF-PMAP-006 edits, both sequences
for res in (False, True):
    pd, td = vds(5, res), vds(8, res)
    new, term = bytearray(d[pd:pd + BS]), bytes(d[td:td + BS])
    put(td + BS, term); put(td + BS + 12, td // BS + 1); retag(td + BS)
    put(td, bytes(new)); put(td + 22, 1, 2); put(td + 12, td // BS); retag(td)
    o = vds(6, res)
    put(o + 264, 70); put(o + 268, 2); put(o + 10, le(o + 10, 2) + 6, 2); put(o + 504, bytes([1, 6, 1, 0, 1, 0])); retag(o)
m = vds(6) + 440
for k in range(2):
    t = le(m + 48 + 4 * k) * BS
    put(t + 56, 64); retag(t)
spare = le(le(m + 48) * BS + 60)
put(fe + 56, 1024, 8); put(fe + 64, 2, 8); put(fe + 172, 32); put(fe + 10, 192, 2)
for k, ref in ((0, 0), (1, 1)):
    put(fe + 176 + 16 * k, 512); put(fe + 180 + 16 * k, 64); put(fe + 184 + 16 * k, ref, 2); put(fe + 186 + 16 * k, bytes(6))
retag(fe)
put((S + 64) * BS, b'P' * BS)      # marker at partition root + 64 (a choice)
put(spare * BS, b'S' * BS)         # marker in the first sector of the spare packet (a choice)
done()
EOF
'''
CHECKS = [
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 40, 2, 32),
    ('pmap:1', 0, 6, bytes([1, 6, 1, 0, 1, 0])), ('lvd', 268, 4, 2), ('lvd', 264, 4, 70), ('lvd', 240, 2, 0x0150),
    ('fe:/f', 0, 2, 261), ('fe:/f', 172, 4, 32), ('fe:/f', 56, 8, 1024), ('fe:/f', 64, 8, 2), ('fe:/f', 10, 2, 192),
    ('fe:/f', 34, 2, ('mask', 7, 1)), good('fe:/f'),
    ('fe:/f', 176, 16, b'\x00\x02\0\0\x40\0\0\0\0\0' + bytes(6)),
    ('fe:/f', 192, 16, b'\x00\x02\0\0\x40\0\0\0\x01\0' + bytes(6)),
    ('st:0', 56, 4, 64), ('st:1', 56, 4, 64),
    ok(lambda i: all(sealed(i.sparing_table(k)) for k in (0, 1))),
    ok(lambda i: i.block(le(i.sparing_table(0), 60)) == b'S' * i.bs),
    ok(lambda i: pb(i, 64) == b'P' * i.bs),
    ok(lambda i: [le(b, 22, 2) for _, b in seq(i) if le(b, 0, 2) == 5] == [0, 1]),
    ok(lambda i: len({le(b, 188) for _, b in seq(i) if le(b, 0, 2) == 5}) == 1),
]
