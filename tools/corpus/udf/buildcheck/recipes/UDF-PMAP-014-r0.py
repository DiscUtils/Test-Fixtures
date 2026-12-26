CASE = 'UDF-PMAP-014'; ROUTE = 0
BY = 'genisoimage'
HOST = '''
mkdir -p tree/sub
echo one >tree/a.txt; echo two >tree/LongMixedCaseName.dat; echo three >tree/sub/inner.txt
$GENISOIMAGE -quiet -udf -o img.img tree
'''
CHECKS = [
    ('lvd', 268, 4, 1), ('lvd', 264, 4, 6),                          # one map, map table of 6 bytes
    ('pmap:0', 0, 1, 1), ('pmap:0', 1, 1, 6), ('pmap:0', 2, 2, 1), ('pmap:0', 4, 2, 0),
    ('pd', 184, 4, 1),                                               # accessType read only
    ('pd', 25, 6, b'+NSR02'), ('pd', 22, 2, 0),
    ('pd', 56, 40, bytes(40)),                                       # notes: no space table or bitmap
    ('lvidiu', 40, 2, 0x102),
]
# domain identifier suffix of the LVD: UDF 1.02, hard and soft write protect (what makes the volume read-only first)
CHECKS += [('lvd', 240, 3, b'\x02\x01\x03')]
