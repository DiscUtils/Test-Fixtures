CASE = 'UDF-VAL-EXTENT-010'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o noadinicb,shortad /dev/vda /mnt
head -c 468992 /dev/zero | tr "\0" A >/mnt/f
sync; umount /mnt'
# 229 short_ads over the base's one extent: their positions depend on the base, so they are written here as raw bytes;
# the editor then sets the lengths and recomputes the CRC over them
python3 -I - <<'PY'
import struct
d = bytearray(open('img.img', 'rb').read())
hits = [o for o in range(0, len(d), 2048) if struct.unpack_from('<H', d, o)[0] in (261, 266)
        and (sum(d[o:o + 16]) - d[o + 4]) & 255 == d[o + 4] and d[o + 27] == 5]
assert len(hits) == 1, hits
o = hits[0]
assert struct.unpack_from('<I', d, o + 212)[0] == 8 and struct.unpack_from('<I', d, o + 216)[0] == 229 * 2048, 'base is not one short_ad'
p = struct.unpack_from('<I', d, o + 220)[0]
for k in range(229):
    struct.pack_into('<II', d, o + 216 + 8 * k, 2048, p + k)
open('img.img', 'wb').write(d)
PY
'''
EDITS = [
    {'structure': 'extendedFileEntry of /f', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 1832, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry of /f', 'field': "descTag.descCRCLength (from the record's how)", 'offset': 10, 'size': 2, 'value': 2032, 'at': 'path:/f'},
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
    ('fe:/f', 0, 2, 266), ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 208, 4, 0), ('fe:/f', 212, 4, 1832),
    ('fe:/f', 10, 2, 2032), ('fe:/f', 56, 8, 229 * 2048), ('nads:/f', 0, 4, 229),
    ('data:/f', 0, 229 * 2048, b'A' * (229 * 2048)),
] + tags('fe:/f')
def pos(k):
    return lambda i: le(i.get('ad:/f:0'), 4, 4) + k
for k in range(229):
    CHECKS += [('ad:/f:%d' % k, 0, 4, 2048), ('ad:/f:%d' % k, 4, 4, pos(k))]
