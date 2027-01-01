CASE = 'UDF-VAL-EXTENT-013'; ROUTE = 1
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o shortad /dev/vda /mnt
head -c 6144 /dev/zero | tr "\0" A >/mnt/f
sync; umount /mnt'
'''
EDITS = [
    {'structure': 'fileEntry of /f', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0x140000000, 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 48, 'at': 'path:/f'},
    {'structure': 'fileEntry of /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 208, 'at': 'path:/f'},
    {'structure': 'allocation descriptors of /f (FE byte 176)', 'field': 'six short_ads', 'offset': 176, 'size': 48, 'value': bytes.fromhex('00f8ffbf0000000000f8ffbf0000000000f8ffbf0000000000f8ffbf0000000000f8ffbf000000000028008000000000'), 'at': 'path:/f'},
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
    ('fe:/f', 56, 8, 0x140000000), ('fe:/f', 64, 8, 0), ('fe:/f', 172, 4, 48), ('fe:/f', 10, 2, 208),
    ('nads:/f', 0, 4, 6),
] + tags('fe:/f')
CHECKS += [('ad:/f:%d' % n, 0, 8, (0xBFFFF800).to_bytes(4, 'little') + bytes(4)) for n in range(5)]
CHECKS += [('ad:/f:5', 0, 8, (0x80002800).to_bytes(4, 'little') + bytes(4))]
