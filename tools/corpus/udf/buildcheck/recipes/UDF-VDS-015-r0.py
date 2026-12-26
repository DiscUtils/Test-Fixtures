CASE = 'UDF-VDS-015'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
def year(i):
    y = int.from_bytes(i.get('pvd')[378:380], 'little')
    return y if 2020 <= y <= 2100 else 0
CHECKS = [
    ('pvd', 376, 2, ('mask', 0xF000, 0x1000)),            # type 1
    ('pvd', 378, 2, year),                                # time of creation
]
# NOT CHECKED zero and -2047/+2047 timezone variants (field-edit routes)
