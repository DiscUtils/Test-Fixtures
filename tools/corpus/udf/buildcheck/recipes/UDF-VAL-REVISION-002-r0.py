CASE = 'UDF-VAL-REVISION-002'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
# plain hd image, 4096 blocks (512 bytes)
HOST = '$MKUDFFS --udfrev=0x0101 --new-file img.img 4096'
CHECKS = [
    ('lvd', 240, 2, 0x0101), ('fsd', 440, 2, 0x0101), ('vds:4', 44, 2, 0x0101),     # domain and IUVD suffix revisions
    ('lvidiu', 40, 2, 0x0000), ('lvidiu', 42, 2, 0x0000), ('lvidiu', 44, 2, 0x0000),
    ('pd', 25, 6, b'+NSR02'),
    ('pd', 0, 2, holds(lambda i: b'\x00NSR02' in i.d[32768:65536])),     # volume recognition sequence
    ('fe:/', 0, 2, 261),
]
# NOT CHECKED sparing identifier suffix (no sparing table on this image)
