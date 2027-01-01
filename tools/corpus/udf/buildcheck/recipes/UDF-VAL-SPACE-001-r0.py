CASE = 'UDF-VAL-SPACE-001'; ROUTE = 0
HOST = 'truncate -s 16M img.img; $MKUDFFS --media-type=hd --space=unallocbitmap img.img'
# partition length is PD offset 192
def plen(i):
    return int.from_bytes(i.get('pd')[192:196], 'little')
CHECKS = [
    ('pd', 56, 4, 0),                        # no unallocated space table
    ('pd', 64, 4, ('ne', 0)),                # bitmap extLength non-zero
    ('sbd', 0, 2, 264),
    # extLength = 24 + ceil(blocks / 8) rounded up to whole blocks
    ('pd', 64, 4, lambda i: -(-(24 + -(-plen(i) // 8)) // i.bs) * i.bs),
    ('sbd', 16, 4, lambda i: plen(i)),       # numOfBits = partition length
    ('sbd', 20, 4, lambda i: -(-plen(i) // 8)),
]
