CASE = 'UDF-STREAM-004'; ROUTE = 0
# default options; 4 MiB (chosen)
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def sd(i):
    f = i.fsd()
    return i.entry(u(f, 472, 2), u(f, 468, 4))
CHECKS = [
    ('fsd', 464, 4, lambda i: i.bs),                                  # extLength = block size
    ('fsd', 468, 4, lambda i: u(i.vds(6), 252, 4) + 1),               # block after the FSD
    ('fsd', 472, 2, 0),
    ('fsd', 0, 2, lambda i: 256 if sd(i)[27] == 13 else 0),           # file type 13
    ('fsd', 0, 2, lambda i: 256 if u(sd(i), 200, 8) == 0 else 0),     # uniqueID 0
    ('lvidiu', 32, 4, 0),                                             # not counted in numFiles
]
