CASE = 'UDF-AD-012'; ROUTE = 0
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o noadinicb,shortad /dev/vda /mnt
head -c 2048 /dev/zero | tr "\0" A >/mnt/big
sync; umount /mnt'
# two.img: the variant of n = 2 extents. The second has the position of the first, known only after the build: raw bytes
# past the base's CRC range (bytes 16 to 223), the editor writes the rest
cp img.img two.img
python3 -I - <<'EOF'
f = open('two.img', 'r+b'); d = f.read()
big = [o for o in range(0, len(d), 2048) if d[o:o + 2] == b'\x0a\x01' and d[o + 27] == 5]
assert len(big) == 1 and d[big[0] + 224:big[0] + 232] == bytes(8), 'file entry of /big'
f.seek(big[0] + 228); f.write(d[big[0] + 220:big[0] + 224])
EOF
'''
EDITS = [
    {'structure': 'short_ad 0 of /big (at FE byte 216)', 'field': 'extLength', 'offset': 216, 'size': 4, 'value': 0x3FFFFFFF, 'at': 'path:/big'},
    {'structure': 'file entry of /big (EFE)', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0x3FFFFFFF, 'at': 'path:/big'},
    {'structure': 'extendedFileEntry of /big', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0x3FFFFFFF, 'at': 'path:/big'},
]
EDITS += [{'structure': 'file entry of /big (EFE)', 'field': f, 'offset': o, 'size': n, 'value': v, 'at': 'path:/big', 'image': 'two'}
          for f, o, n, v in (('short_ad 0 extLength', 216, 4, 0x3FFFFFFF), ('short_ad 1 extLength', 224, 4, 0x3FFFFFFF),
                             ('informationLength', 56, 8, 0x7FFFFFFE), ('objectSize', 64, 8, 0x7FFFFFFE),
                             ('lengthAllocDescs', 212, 4, 16), ('descCRCLength', 10, 2, 216))]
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
    ('fe:/big', 0, 2, 266), ('fe:/big', 34, 2, ('mask', 7, 0)), ('fe:/big', 208, 4, 0), ('fe:/big', 212, 4, 8),
    ('fe:/big', 56, 8, 0x3FFFFFFF), ('fe:/big', 64, 8, 0x3FFFFFFF), ('fe:/big', 72, 8, 1),
    ('nads:/big', 0, 4, 1), ('ad:/big:0', 0, 4, 0x3FFFFFFF), ('ad:/big:0', 4, 4, ('ne', 0)),
] + tags('fe:/big')
CHECKS += [('two!' + c[0], *c[1:]) for c in [
    ('fe:/big', 0, 2, 266), ('fe:/big', 34, 2, ('mask', 7, 0)), ('fe:/big', 212, 4, 16), ('fe:/big', 10, 2, 216),
    ('fe:/big', 56, 8, 0x7FFFFFFE), ('fe:/big', 64, 8, 0x7FFFFFFE), ('fe:/big', 72, 8, 1), ('nads:/big', 0, 4, 2),
    ('ad:/big:0', 0, 4, 0x3FFFFFFF), ('ad:/big:1', 0, 4, 0x3FFFFFFF),
    ('ad:/big:1', 4, 4, lambda i: le(i.get('ad:/big:0'), 4, 4))] + tags('fe:/big')]
