CASE = 'UDF-FSD-009'; ROUTE = 0
# texts chosen: LVID 'lvidtext', FSID 'fsidtext'
HOST = 'truncate -s 4M img.img; $MKUDFFS --lvid=lvidtext --fsid=fsidtext img.img'
CHECKS = [
    ('fsd', 48, 1, 0), ('fsd', 49, 23, b'OSTA Compressed Unicode'),
    ('fsd', 112, 9, b'\x08lvidtext'), ('fsd', 239, 1, 9),
    ('fsd', 240, 1, 0), ('fsd', 241, 23, b'OSTA Compressed Unicode'),
    ('fsd', 304, 9, b'\x08fsidtext'), ('fsd', 335, 1, 9),
]
# NOT CHECKED copyrightFileIdent and abstractFileIdent (record: filled only by the field edit route)
