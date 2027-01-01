CASE = 'UDF-VAL-EXTENT-030'; ROUTE = 0
# NOT CHECKED the move to short_ad extents (not part of this route; see record notes)
HOST = 'truncate -s 8M img.img; $MKUDFFS --ad=inicb img.img'
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 56, 8, lambda i: int.from_bytes(i.get('fe:/')[212:216], 'little')),   # informationLength = FID bytes
    ('fid:/', 12, 4, lambda i: i.get('fe:/')[12:16]),     # parent FID tagLocation = the FE's
    ('fe:/', 10, 2, lambda i: 216 + int.from_bytes(i.get('fe:/')[208:212], 'little') + int.from_bytes(i.get('fe:/')[212:216], 'little') - 16),
]
