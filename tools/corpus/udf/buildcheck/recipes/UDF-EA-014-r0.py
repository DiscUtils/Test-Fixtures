CASE = 'UDF-EA-014'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
$MKUDFFS --new-file --udfrev=0x0150 img.img 4096
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf /dev/vda /mnt
mknod /mnt/dev0 c 1 3
sync; umount /mnt'
python3 -I - <<'PY'
import struct
d = bytearray(open('img.img', 'rb').read())
hits = [o for o in range(0, len(d), 512) if struct.unpack_from('<H', d, o)[0] in (261, 266)
        and (sum(d[o:o + 16]) - d[o + 4]) & 255 == d[o + 4] and d[o + 27] == 7]
assert len(hits) == 1, hits
o = hits[0]
assert struct.unpack_from('<I', d, o + 168)[0] == 80, 'L_EA is not 80'
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
# the EA header's own tag (the editor cannot recompute a nested one): CRC over the two new locations, then checksum
h = o + 176
assert struct.unpack_from('<H', d, h + 10)[0] == 8
struct.pack_into('<H', d, h + 8, crc(struct.pack('<II', 36, 36)))
d[h + 4] = (sum(d[h:h + 4]) + sum(d[h + 5:h + 16])) & 255
open('img.img', 'wb').write(d)
PY
'''
EDITS = [
    {'structure': 'fileEntry of /dev0', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 36, 'at': 'path:/dev0'},
    {'structure': 'fileEntry of /dev0', 'field': 'descTag.descCRCLength (record: recompute CRC length)', 'offset': 10, 'size': 2, 'value': 196, 'at': 'path:/dev0'},
    {'structure': 'extendedAttrHeaderDesc', 'field': 'impAttrLocation', 'offset': 192, 'size': 4, 'value': 36, 'at': 'path:/dev0'},
    {'structure': 'extendedAttrHeaderDesc', 'field': 'appAttrLocation', 'offset': 196, 'size': 4, 'value': 36, 'at': 'path:/dev0'},
    {'structure': 'genericFormat of the deviceSpec attribute', 'field': 'attrLength', 'offset': 208, 'size': 4, 'value': 12, 'at': 'path:/dev0'},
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
def holds(c):
    return ('avdp', 0, 2, lambda i: 2 if c(i) else 0xFFFF)
BASE = [('fe:/dev0', 0, 2, 261), ('fe:/dev0', 27, 1, 7), ('fe:/dev0', 172, 4, 0), ('fe:/dev0', 176, 2, 262),
        holds(lambda i: tag_good(i.get('fe:/dev0')[176:200]))] + tags('fe:/dev0')
CHECKS = BASE + [
    ('fe:/dev0', 168, 4, 36), ('fe:/dev0', 10, 2, 196), ('fe:/dev0', 192, 4, 36), ('fe:/dev0', 196, 4, 36),
    ('fe:/dev0', 200, 4, 12), ('fe:/dev0', 204, 1, 1), ('fe:/dev0', 208, 4, 12),
    ('fe:/dev0', 216, 4, 1), ('fe:/dev0', 220, 4, 3),     # the rest of deviceSpec stays on disk past L_EA
]
