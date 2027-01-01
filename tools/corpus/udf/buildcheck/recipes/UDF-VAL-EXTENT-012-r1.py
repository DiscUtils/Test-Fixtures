CASE = 'UDF-VAL-EXTENT-012'; ROUTE = 1
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o noadinicb,shortad /dev/vda /mnt
head -c 2048 /dev/zero | tr "\0" A >/mnt/f
sync; umount /mnt'
'''
EDITS = [
    {'structure': 'short_ad 1 of /f (at FE byte 224)', 'field': 'extLength', 'offset': 224, 'size': 4, 'value': 0, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry of /f', 'field': 'lengthAllocDescs (old 8 + 8)', 'offset': 212, 'size': 4, 'value': 16, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry of /f', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 216, 'at': 'path:/f'},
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
    ('fe:/f', 0, 2, 266), ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 208, 4, 0), ('fe:/f', 212, 4, 16),
    ('fe:/f', 10, 2, 216), ('fe:/f', 216, 4, 2048), ('fe:/f', 224, 8, bytes(8)), ('nads:/f', 0, 4, 1),
    ('fe:/f', 56, 8, 2048),
] + tags('fe:/f')
