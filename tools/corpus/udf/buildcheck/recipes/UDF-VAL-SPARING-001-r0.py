CASE = 'UDF-VAL-SPARING-001'; ROUTE = 0
# 8 MiB image (chosen)
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img'
CHECKS = [
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2), ('pmap:0', 44, 4, 312),
    ('st:0', 0, 2, 0), ('st:1', 0, 2, 0),                 # tag identifier 0
    ('st:0', 48, 2, 32), ('st:1', 48, 2, 32),             # 1024 / 32 entries
    ('st:0', 52, 4, 0), ('st:1', 52, 4, 0),               # sequenceNum
    ('st:1', 16, 296, lambda i: i.sparing_table(0)[16:312]),   # both tables identical past the tag
]

def mapped(img, t, n, step):
    return lambda i: int.from_bytes(i.sparing_table(t)[60:64], 'little') + step * n
def unused(name, tables, entries, step):
    for t in range(tables):
        for n in range(entries):
            CHECKS.append((name + 'st:%d' % t, 56 + 8 * n, 4, 0xFFFFFFFF))
            if n:
                CHECKS.append((name + 'st:%d' % t, 60 + 8 * n, 4, mapped(name, t, n, step)))
unused('', 2, 32, 32)
