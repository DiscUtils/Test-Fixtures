# Base values the record leaves relative (bitmap byte, free count) are written by HOST. The record's offset 125 of the bitmap
# counts from the bitmap itself, byte 24 of its descriptor.
CASE = 'UDF-VAL-EXTENT-019'; ROUTE = 0

def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc), 10, 2)])),
            (loc, 4, 1, lambda i: (sum(i.get(loc)[:4]) + sum(i.get(loc)[5:16])) & 0xFF)]
def holds(f):      # a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw,shortad,noadinicb /dev/vda /mnt; head -c 6144 /dev/zero | tr "\\0" A >/mnt/f; sync; umount /mnt'
python3 -I - <<'PY'
import struct
B = 2048
d = bytearray(open('img.img', 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    d[o + 8:o + 10] = struct.pack('<H', crc(d[o + 16:o + 16 + le(o + 10, 2)]))
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
def vds(t): return next(o for o in ((le(256 * B + 20) + n) * B for n in range(16)) if le(o, 2) == t)
pd, lvd = vds(5), vds(6)
sbd = (le(pd + 188) + le(pd + 68)) * B
assert le(sbd, 2) == 264 and d[sbd + 24 + 125] & 3 == 3, 'blocks 1000 and 1001 are not free'
d[sbd + 24 + 125] &= ~3 & 0xFF
retag(sbd)
o = le(lvd + 436) * B
while le(o + B, 2) == 9: o += B
assert le(o, 2) == 9
d[o + 80:o + 84] = struct.pack('<I', le(o + 80) - 2)
retag(o)
open('img.img', 'wb').write(d)
PY
'''
EDITS = [
    {'structure': 'fileEntry of /f', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 16, 'at': 'path:/f'},
    {'structure': 'allocation descriptors of /f', 'field': 'short_ad[1]', 'offset': 184, 'size': 8,
     'value': (0x40001000).to_bytes(4, 'little') + (1000).to_bytes(4, 'little'), 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 5, 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 176, 'at': 'path:/f'},
]
CHECKSUM = 'recompute'
def freebit(i, n):
    return i.get('sbd')[24 + n // 8] >> (n % 8) & 1
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 168, 4, 0),
    ('fe:/f', 172, 4, 16),
    ('fe:/f', 10, 2, 176),
    ('fe:/f', 56, 8, 6144),
    ('fe:/f', 64, 8, 5),
    ('nads:/f', 0, 4, 2),
    ('ad:/f:0', 0, 4, 6144),                      # recorded, the whole size
    ('ad:/f:1', 0, 4, 0x40001000),                # type 1, two blocks, past the size
    ('ad:/f:1', 4, 4, 1000),
    holds(lambda i: not freebit(i, 1000) and not freebit(i, 1001) and freebit(i, 1002)),
    ('lvid', 80, 4, lambda i: sum(freebit(i, n) for n in range(le(i.get('sbd'), 16)))),
    *tags('fe:/f'), *tags('sbd'), *tags('lvid'),
]
