CASE = 'UDF-VAL-REVISION-001'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = '$MKUDFFS --media-type=bdr --udfrev=0x0260 --new-file img.img 4096'
CHECKS = [
    ('lvd', 240, 2, 0x0260), ('fsd', 440, 2, 0x0260), ('vds:4', 44, 2, 0x0260),     # domain and IUVD suffix revisions
    ('lvidiu', 40, 2, 0x0250), ('lvidiu', 42, 2, 0x0260), ('lvidiu', 44, 2, 0x0260),
    ('pd', 25, 6, b'+NSR03'),
    ('pd', 0, 2, holds(lambda i: b'\x00NSR03' in i.d[32768:65536])),     # volume recognition sequence
    ('fe:/', 0, 2, 266),
    ('pd', 184, 4, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('vatfe', 27, 1, 248),
]
# NOT CHECKED sparing identifier suffix (no sparing table on this image)
