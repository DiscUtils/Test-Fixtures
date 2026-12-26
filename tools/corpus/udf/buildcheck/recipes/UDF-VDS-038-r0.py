CASE = 'UDF-VDS-038'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 1024'
# NOT CHECKED the values of impIdent and impUse (the record states none: "read them from the build dump")
CHECKS = [
    ('lvd', 273, 23, ('ne', 0)),   # impIdent filled by the writer
    ('lvd', 432, 4, 8192),         # integritySeqExt follows the 128-byte impUse at 304
    ('lvd', 440, 2, 0x0601),       # the partition maps follow at 440
]
