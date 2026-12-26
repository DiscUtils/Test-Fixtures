CASE = 'UDF-AD-029'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o longad /dev/vda /mnt
head -c 2048 /dev/zero | tr "\0" A >/mnt/f
sync; umount /mnt'
'''
EDITS = [
    {'structure': 'long_ad 0 of /f (at FE byte 216)', 'field': 'impUse', 'offset': 226, 'size': 6, 'value': bytes.fromhex('000001000000'), 'at': 'path:/f'},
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
    ('fe:/f', 0, 2, 266), ('fe:/f', 34, 2, ('mask', 7, 1)), ('fe:/f', 56, 8, 2048), ('fe:/f', 212, 4, 16),
    ('nads:/f', 0, 4, 1), ('ad:/f:0', 0, 4, 2048), ('data:/f', 0, 2048, b'A' * 2048),
    ('ad:/f:0', 10, 6, bytes.fromhex('000001000000')),
] + tags('fe:/f')
