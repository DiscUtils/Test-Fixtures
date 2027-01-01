CASE = 'UDF-VAL-FILE-002'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file img.img 4096
# NSRDesc identifier NSR03 -> NSR02: a recognition descriptor has no tag and the editor refuses it with a recomputing
# --tag, so raw bytes (second descriptor of the sequence at byte 32768, 2048-byte steps)
test "$(dd if=img.img bs=1 skip=34817 count=5 2>/dev/null)" = NSR03
printf NSR02 | dd of=img.img bs=1 seek=34817 conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'partitionDesc, main and reserve sequence', 'field': 'partitionContents.ident', 'offset': 25, 'size': 6, 'value': bytes.fromhex('2b4e53523032'), 'at': 'both:pd'},
    {'structure': 'logicalVolDesc, main and reserve sequence', 'field': 'domainIdent.suffix.UDFRevision', 'offset': 240, 'size': 2, 'value': 0x150, 'at': 'both:lvd'},
    {'structure': 'fileSetDesc', 'field': 'domainIdent.suffix.UDFRevision', 'offset': 440, 'size': 2, 'value': 0x150, 'at': 'fsd'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'minUDFReadRev', 'offset': 128, 'size': 2, 'value': 0x150, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'minUDFWriteRev', 'offset': 130, 'size': 2, 'value': 0x150, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'maxUDFWriteRev', 'offset': 132, 'size': 2, 'value': 0x150, 'at': 'lvid'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def tagged(loc, base=0, img=''):
    """tag checksum and CRC of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(img + loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + int.from_bytes(sub(i)[10:12], 'little')])),
            (img + loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
CHECKS = [('avdp', 0, 2, lambda i: 2 if i.d[34817:34822] == b'NSR02' else 0),
          ('fe:/', 0, 2, 266), ('pd', 25, 6, b'+NSR02'), ('lvd', 240, 2, 0x0150), ('fsd', 440, 2, 0x0150),
          ('lvidiu', 40, 2, 0x0150), ('lvidiu', 42, 2, 0x0150), ('lvidiu', 44, 2, 0x0150),
          ('rvds:5', 25, 6, b'+NSR02'), ('rvds:6', 240, 2, 0x0150)]
for loc in ('pd', 'lvd', 'fsd', 'lvid', 'rvds:5', 'rvds:6'):
    CHECKS += tagged(loc)
