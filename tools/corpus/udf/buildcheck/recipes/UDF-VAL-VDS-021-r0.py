CASE = 'UDF-VAL-VDS-021'; ROUTE = 0
BY = 'genisoimage'
HOST = '''
mkdir -p tree/sub
echo one >tree/a.txt; echo two >tree/LongMixedCaseName.dat; echo three >tree/sub/inner.txt
$GENISOIMAGE -quiet -udf -o img.img tree
'''
# the record's order: PVD, IUVD, PD, LVD, USD, TD (tags 1, 4, 5, 6, 7, 8; sequence numbers 0 to 4, TD 0), then ten zero
# blocks; main at block 32, reserve at 48
CHECKS = [(s + ':%d' % n, 0, 2, t) for s in ('seq', 'rseq') for n, t in enumerate((1, 4, 5, 6, 7, 8))]
CHECKS += [(s + ':%d' % n, 16, 4, v) for s in ('seq', 'rseq') for n, v in enumerate((0, 1, 2, 3, 4))]
CHECKS += [(s + ':%d' % n, 0, 2048, bytes(2048)) for s in ('seq', 'rseq') for n in range(6, 16)]
CHECKS += [
    ('avdp', 16, 8, (32768).to_bytes(4, 'little') + (32).to_bytes(4, 'little')),
    ('avdp', 24, 8, (32768).to_bytes(4, 'little') + (48).to_bytes(4, 'little')),
    ('lvd', 10, 2, 430), ('seq:4', 10, 2, 8),
    ('lvid', 0, 2, 9), ('lvidiu', 40, 2, 0x102), ('lvidiu', 42, 2, 0x102),
]
