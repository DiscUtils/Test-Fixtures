CASE = 'UDF-VDS-037'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 1024'
def at(i, n):           # block n of the LVID extent
    return i.block(int.from_bytes(i.get('lvd')[436:440], 'little') + n)
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    ('lvd', 432, 4, 8192),
    holds(lambda i: i.bs == 512),                     # 16 blocks of 512
    holds(lambda i: at(i, 0)[0:2] == b'\x09\x00'),    # LVID in the first block
    holds(lambda i: at(i, 1)[0:2] == b'\x08\x00'),    # TD after it
]
