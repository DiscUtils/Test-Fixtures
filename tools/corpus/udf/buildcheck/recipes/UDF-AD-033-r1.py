CASE = 'UDF-AD-033'; ROUTE = 1
# HOST makes the Linux-written base itself: it boots the pinned 7.3 kernel on the image (vm-run.sh), as EDITS need HOST
# the record allows 0 or the FE's block; nostrict writes the FE's block, so 0 is the value that changes it
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf -o nostrict,shortad /dev/vda /mnt
head -c 2048 /dev/zero | tr "\0" A >/tmp/chunk
i=0; while [ $i -lt 235 ]; do cat /tmp/chunk >>/mnt/f; cat /tmp/chunk >>/mnt/filler; i=$((i+1)); done
rm /mnt/filler
sync; umount /mnt'
'''
EDITS = [
    {'structure': 'allocExtDesc 0 of /f', 'field': 'previousAllocExtLocation', 'offset': 16, 'size': 4, 'value': 0, 'at': 'aed:0:/f'},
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
def aed(i):
    a = i.ads(*i.lookup('f'))[233]
    return i.pblock(a[3], a[4])
def holds(c):       # a claim on the AED has no locator: compared against the anchor's tag (2)
    return ('avdp', 0, 2, lambda i: 2 if c(i) else 0xFFFF)
CHECKS = [
    ('fe:/f', 0, 2, 261), ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 56, 8, 235 * 2048), ('fe:/f', 172, 4, 234 * 8),
    ('nads:/f', 0, 4, 236), ('ad:/f:233', 0, 4, 0xC0000000 | 2048),
    holds(lambda i: le(aed(i), 0, 2) == 258), holds(lambda i: tag_good(aed(i))),
    holds(lambda i: le(aed(i), 16, 4) == 0),
]
