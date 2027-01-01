CASE = 'UDF-VAL-EXTENT-015'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o shortad /dev/vda /mnt
head -c 2048 /dev/zero | tr "\0" A >/mnt/f; head -c 2048 /dev/zero | tr "\0" B >>/mnt/f
sync; umount /mnt'
# the two short_ads name the base's data block P, known only after the build: written here as raw bytes
python3 -I - <<'PY'
import struct
d = bytearray(open('img.img', 'rb').read())
hits = [o for o in range(0, len(d), 2048) if struct.unpack_from('<H', d, o)[0] in (261, 266)
        and (sum(d[o:o + 16]) - d[o + 4]) & 255 == d[o + 4] and d[o + 27] == 5]
assert len(hits) == 1, hits
o = hits[0]
assert struct.unpack_from('<I', d, o + 168)[0] == 0 and struct.unpack_from('<II', d, o + 172) == (8, 4096), 'base is not one short_ad of 4096'
p = struct.unpack_from('<I', d, o + 180)[0]
struct.pack_into('<IIII', d, o + 176, 2048, p + 1, 2048, p)
open('img.img', 'wb').write(d)
PY
'''
EDITS = [
    {'structure': 'fileEntry of /f', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 16, 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 176, 'at': 'path:/f'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def cksum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def tag_good(b):
    return cksum(b) == b[4] and le(b, 8, 2) == crc(b[16:16 + le(b, 10, 2)])
def tags(loc):      # tag checksum and descriptor CRC
    return [(loc, 4, 1, lambda i: cksum(i.get(loc))),
            (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc), 10, 2)]))]
CHECKS = [
    ('fe:/f', 0, 2, 261), ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 168, 4, 0),
    ('fe:/f', 56, 8, 4096), ('fe:/f', 172, 4, 16), ('fe:/f', 10, 2, 176), ('nads:/f', 0, 4, 2),
    ('ad:/f:0', 0, 4, 2048), ('ad:/f:1', 0, 4, 2048),
    ('ad:/f:0', 4, 4, lambda i: le(i.get('ad:/f:1'), 4, 4) + 1),
    ('data:/f', 0, 4096, b'B' * 2048 + b'A' * 2048),
] + tags('fe:/f')
