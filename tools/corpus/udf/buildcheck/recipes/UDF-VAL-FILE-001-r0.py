CASE = 'UDF-VAL-FILE-001'; ROUTE = 0
# 4096 blocks (choice); default revision 2.01
HOST = '$MKUDFFS --new-file img.img 4096'
def fidbytes(i):
    return sum(len(raw) for _, _, raw in i.fids(*i.lookup('')))
def streamdir(i):
    f = i.fsd()
    fe = i.entry(int.from_bytes(f[472:474], 'little'), int.from_bytes(f[468:472], 'little'))
    return int.from_bytes(fe[:2], 'little')
CHECKS = [
    ('lvidiu', 40, 2, 0x0201),
    ('fe:/', 0, 2, 266),
    ('fe:/', 0, 2, lambda i: streamdir(i)),                               # system stream directory is an EFE too
    ('fe:/', 56, 8, lambda i: fidbytes(i)),                               # informationLength = FID bytes
    ('fe:/', 64, 8, lambda i: fidbytes(i)),                               # objectSize
    ('fe:/', 104, 12, ('ne', 0)),                                         # createTime filled
]
