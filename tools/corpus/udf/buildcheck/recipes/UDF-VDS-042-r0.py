CASE = 'UDF-VDS-042'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 1024'
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    ('avdp', 16, 4, 8192), ('avdp', 20, 4, 96),     # main VDS: 16 blocks at 96
    # PVD, LVD, PD, USD, IUVD, TD in blocks 96-101
    holds(lambda i: [int.from_bytes(i.block(96 + n)[0:2], 'little') for n in range(6)] == [1, 6, 5, 7, 4, 8]),
    holds(lambda i: i.block(102, 10) == bytes(10 * i.bs)),     # 10 blank blocks
]
