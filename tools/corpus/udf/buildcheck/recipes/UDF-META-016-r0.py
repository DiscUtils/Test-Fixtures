CASE = 'UDF-META-016'; ROUTE = 0
# Base: UDF-META-001 build[0] (no recipe for it in recipes/), made in HOST; the case's edits are EDITS.
# NOT CHECKED Linux not checking the file types.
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
def m(i):
    return i.get('lvd')[446:510]
L1 = 1767                      # L - 1, L = 1768 (record)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 --blocksize=2048 img.img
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
L = le(vds(5) + 192)
blk = lambda n: bytes(d[P(n):P(n) + BS])
def copy(src, *dst):
    for n in dst:
        put(P(n), src)
copy(blk(1), 32)
copy(blk(3), 33)
copy(blk(33), 1, 2, L - 1)
copy(blk(0), 3)
lv = LVID(); save = bytes(d[lv + 88:lv + 134])
MAP = bytes.fromhex('02400000002a554446204d6574616461746120506172746974696f6e500204050000000001000000010000000000000002000000200000002000000000000000')
for res in (False, True):
    o = vds(6, res)
    put(o + 446, MAP); put(o + 446 + 44, L - 1); put(o + 10, 494, 2); put(o + 240, 0x0250, 2)
    put(o + 252, 0); put(o + 256, 1, 2); put(o + 264, 70); put(o + 268, 2); retag(o)
    o = vds(4, res); put(o + 44, 0x0250, 2); retag(o)
o = P(32); put(o + 12, 0); put(o + 404, 1); put(o + 408, 1, 2); put(o + 440, 0x0250, 2); put(o + 464, bytes(16)); retag(o)
o = P(33); put(o + 12, 1); put(o + 228, 1); put(o + 240, 1); put(o + 244, 1, 2); retag(o + 216); retag(o)
for lbn, ftype, info, blocks, adl, adp in ((1, 250, 65536, 32, 65536, 32), (L - 1, 251, 65536, 32, 65536, 32), (2, 252, 28, 1, 28, 3)):
    o = P(lbn)
    put(o + 12, lbn); put(o + 10, 208, 2); put(o + 27, ftype, 1); put(o + 34, le(o + 34, 2) & ~7, 2); put(o + 48, 0, 2)
    put(o + 56, info, 8); put(o + 64, info, 8); put(o + 72, blocks, 8); put(o + 200, 0, 8); put(o + 212, 8)
    put(o + 216, adl); put(o + 220, adp); put(o + 224, bytes(32)); retag(o)
o = P(3); put(o + 12, 3); put(o + 10, 8, 2); put(o + 16, 32); put(o + 20, 4); put(o + 24, bytes.fromhex('fcffffff')); retag(o)
# the record gives offsets 4 and 220 for partition 0's bitmap: taken as offsets into the bitmap bytes (after the 24-byte header)
o = P(0); put(o + 24 + 4, bytes(4)); d[o + 24 + (L - 1) // 8] &= ~(1 << (L - 1) % 8) & 0xFF; retag(o)
o = lv
put(o + 72, 2); put(o + 80, le(o + 80) - 33); put(o + 84, 30); put(o + 88, L); put(o + 92, 32)
put(o + 96, save); put(o + 96 + 40, 0x0250, 2); put(o + 96 + 42, 0x0250, 2); put(o + 96 + 44, 0x0250, 2); put(o + 10, 126, 2)
retag(o)
done()
EOF
'''
EDITS = [
    {'structure': 'extendedFileEntry of the metadata  file entry (partition 0 block 1)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1,
     'value': 250, 'at': 'lb:0:1'},
    {'structure': 'extendedFileEntry of the metadata mirror file entry (partition 0 block L-1)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1,
     'value': 251, 'at': 'lb:0:1767'},
    {'structure': 'extendedFileEntry of the metadata bitmap file entry (partition 0 block 2)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1,
     'value': 252, 'at': 'lb:0:2'},
    {'structure': 'metadataPartitionMap (partition map 1 of the logical volume descriptor, main copy)', 'field': 'metadataFileLoc', 'offset': 486, 'size': 4,
     'value': 1, 'at': 'main:lvd'},
    {'structure': 'metadataPartitionMap (partition map 1 of the logical volume descriptor, main copy)', 'field': 'metadataMirrorFileLoc', 'offset': 490, 'size': 4,
     'value': 1767, 'at': 'main:lvd'},
    {'structure': 'metadataPartitionMap (partition map 1 of the logical volume descriptor, main copy)', 'field': 'metadataBitmapFileLoc', 'offset': 494, 'size': 4,
     'value': 2, 'at': 'main:lvd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ok(lambda i: pb(i, 1)[27] == 250), ok(lambda i: pb(i, L1)[27] == 251), ok(lambda i: pb(i, 2)[27] == 252),
    ('lvd', 486, 4, 1), ('lvd', 490, 4, 1767), ('lvd', 494, 4, 2),
    ok(lambda i: le(i.get('pd'), 192) == 1768),
    ('lvd', 268, 4, 2), ('lvd', 264, 4, 70), ('lvd', 446, 2, b'\x02\x40'), ('lvd', 451, 23, b'*UDF Metadata Partition'),
    ('lvd', 240, 2, 0x0250), ('lvd', 252, 6, b'\0\0\0\0\x01\0'),
    ('lvd', 486, 4, 1), ('lvd', 490, 4, 1767),
    good('lvd'), good('vds:6'), good('rvds:6'),
    ok(lambda i: le(pb(i, 32), 0, 2) == 256 and le(pb(i, 32), 12) == 0 and sealed(pb(i, 32))),
    ok(lambda i: le(pb(i, 33), 0, 2) == 266 and le(pb(i, 33), 12) == 1 and sealed(pb(i, 33)) and sealed(pb(i, 33)[216:])),
    ok(lambda i: all(le(pb(i, n), 0, 2) == 266 and le(pb(i, n), 12) == n and sealed(pb(i, n)) for n in (1, 2, L1))),
    ok(lambda i: all(le(pb(i, n), 216) == 65536 and le(pb(i, n), 220) == 32 and pb(i, n)[34] & 7 == 0 for n in (1, L1))),
    ok(lambda i: le(pb(i, 2), 216) == 28 and le(pb(i, 2), 220) == 3),
    ok(lambda i: le(pb(i, 3), 0, 2) == 264 and le(pb(i, 3), 16) == 32 and le(pb(i, 3), 20) == 4 and sealed(pb(i, 3))),
    # partition 0 bitmap: metadata area 32..63 and the mirror entry's block allocated
    ok(lambda i: pb(i, 0)[28:32] == bytes(4) and not pb(i, 0)[24 + L1 // 8] >> (L1 % 8) & 1),
]
