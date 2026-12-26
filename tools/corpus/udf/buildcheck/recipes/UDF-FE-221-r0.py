CASE = 'UDF-FE-221'; ROUTE = 0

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
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; echo hello >/mnt/f; sync; umount /mnt'
'''
ID = b'\x00-wrudf (0.0.5)'.ljust(24, b'\0') + b'\x04\x05' + bytes(6)      # flags 0, identifier, OS class 4, OS identifier 5
EDITS = [
    {'structure': 'fileEntry of /f', 'field': 'impIdent', 'offset': 128, 'size': 32, 'value': ID, 'at': 'path:/f'},
    {'structure': 'last LVID, implementation use', 'field': 'impIdent', 'offset': 88, 'size': 32, 'value': ID, 'at': 'lvid'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 128, 32, ID),
    ('data:/f', 0, 6, b'hello\n'),
    ('lvid', 72, 4, 1),
    ('lvidiu', 0, 32, ID),
    *tags('fe:/f'), *tags('lvid'),
]
