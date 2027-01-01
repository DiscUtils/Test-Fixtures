CASE = 'UDF-VAL-REVISION-005'; ROUTE = 0
WRITER = ('udftools@1.3',)
# mkudffs 1.3 has no --new-file: the file is made first (8 MiB is a choice); default media hd
HOST = 'truncate -s 8M img.img; $MKUDFFS --udfrev=0x0250 img.img'

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ok(lambda i: b'NSR03' in i.d[32768:65536]),
    ('lvd', 240, 2, 0x0250),                  # domain identifier revision
    ('lvidiu', 40, 2, 0x0250),                # minUDFReadRev
    ('lvidiu', 42, 2, 0x0250),                # minUDFWriteRev (above 0x0201: rw refused)
    ('lvd', 268, 4, 1),                       # one partition map: no metadata partition
    ('pmap:0', 0, 1, 1),                      # type 1, not virtual
    ('fe:/', 0, 2, 266),                      # Extended File Entry
]
