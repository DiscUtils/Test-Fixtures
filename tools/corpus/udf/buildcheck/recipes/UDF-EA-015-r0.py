CASE = 'UDF-EA-015'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
$MKUDFFS --new-file --udfrev=0x0150 img.img 4096
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf /dev/vda /mnt
mknod /mnt/dev0 c 1 3
sync; umount /mnt'
'''
EDITS = [
    {'structure': 'genericFormat of the deviceSpec attribute', 'field': 'attrSubtype', 'offset': 204, 'size': 1, 'value': 2, 'at': 'path:/dev0'},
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
    ('fe:/dev0', 168, 4, 80), ('fe:/dev0', 200, 4, 12), ('fe:/dev0', 204, 1, 2), ('fe:/dev0', 208, 4, 56),
    ('fe:/dev0', 216, 4, 1), ('fe:/dev0', 220, 4, 3),
]
