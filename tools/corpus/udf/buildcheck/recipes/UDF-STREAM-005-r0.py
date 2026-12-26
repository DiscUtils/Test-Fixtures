CASE = 'UDF-STREAM-005'; ROUTE = 0
# Base: UDF-STREAM-002 build[0] (no recipe): mkudffs --udfrev=0x0201, root EFE stream directory ICB = the FSD's
# (copied in HOST; 4 MiB is a choice). Revision fields are EDITS.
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
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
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
fsd = P(le(vds(6) + 252))
root = P(le(fsd + 404))
assert le(root, 2) == 266 and le(fsd + 464), 'base has no EFE root or no system stream directory'
put(root + 152, bytes(d[fsd + 464:fsd + 474])); retag(root)
done()
EOF
'''
EDITS = [
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'minUDFReadRev', 'offset': 128, 'size': 2,
     'value': 336, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'minUDFWriteRev', 'offset': 130, 'size': 2,
     'value': 336, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'maxUDFWriteRev', 'offset': 132, 'size': 2,
     'value': 336, 'at': 'lvid'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'domainIdent.suffix.UDFRevision', 'offset': 240, 'size': 2,
     'value': 336, 'at': 'both:lvd'},
    {'structure': 'fileSetDesc', 'field': 'domainIdent.suffix.UDFRevision', 'offset': 440, 'size': 2,
     'value': 336, 'at': 'fsd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvid', 72, 4, 1), ('lvid', 128, 2, 0x0150), ('lvid', 130, 2, 0x0150), ('lvid', 132, 2, 0x0150),
    ('lvd', 240, 2, 0x0150), ('rvds:6', 240, 2, 0x0150), ('fsd', 440, 2, 0x0150),
    good('lvid'), good('vds:6'), good('rvds:6'), good('fsd'),
    ('fe:/', 0, 2, 266), ('fe:/', 152, 4, lambda i: i.bs), ('fe:/', 152, 10, lambda i: i.fsd()[464:474]), good('fe:/'),
    ok(lambda i: i.entry(le(i.get('fe:/'), 160, 2), le(i.get('fe:/'), 156))[27] == 13),
]
