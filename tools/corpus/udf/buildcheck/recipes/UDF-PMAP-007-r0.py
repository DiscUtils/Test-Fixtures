CASE = 'UDF-PMAP-007'; ROUTE = 0
# the udfrev variation: one image per revision
HOST = '$MKUDFFS --media-type=hd --spartable=2 --packetlen=32 --udfrev=0x0150 --new-file img.img 32768; $MKUDFFS --media-type=hd --spartable=2 --packetlen=32 --udfrev=0x0200 --new-file b.img 32768; $MKUDFFS --media-type=hd --spartable=2 --packetlen=32 --udfrev=0x0201 --new-file c.img 32768'
CHECKS = [
    ('img!pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('img!pmap:0', 28, 2, 0x0150),
    ('img!pmap:0', 40, 2, 32),
    ('img!pmap:0', 42, 1, 2),
    ('img!pmap:0', 44, 4, 312),
    ('img!st:0', 48, 2, 32),
    ('b!pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('b!pmap:0', 28, 2, 0x0200),
    ('b!pmap:0', 40, 2, 32),
    ('b!pmap:0', 42, 1, 2),
    ('b!pmap:0', 44, 4, 312),
    ('b!st:0', 48, 2, 32),
    ('c!pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('c!pmap:0', 28, 2, 0x0201),
    ('c!pmap:0', 40, 2, 32),
    ('c!pmap:0', 42, 1, 2),
    ('c!pmap:0', 44, 4, 312),
    ('c!st:0', 48, 2, 32),
]
