CASE = 'UDF-VAL-BLOCK-006'; ROUTE = 0
WRITER = ('udftools@2.2',)
HOST = r'''
$MKUDFFS --new-file --blocksize=512 --bootarea=mbr img.img 600
'''
CHECKS = [
    ('avdp', 0, 2, lambda i: 2 if i.d[510:512] == b'\x55\xaa' else 0xDEAD),    # MBR
    ('avdp', 20, 4, 1),                                                          # main VDS from block 1
    ('avdp', 0, 2, lambda i: 2 if int.from_bytes(i.get('lvd')[436:440], 'little') < 64 else 0xDEAD),   # LVID below 32 KiB
    ('avdp', 0, 2, lambda i: 2 if i.d[32769:32774] == b'BEA01' else 0xDEAD),
]
