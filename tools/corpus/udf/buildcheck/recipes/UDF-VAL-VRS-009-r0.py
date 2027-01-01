CASE = 'UDF-VAL-VRS-009'; ROUTE = 0
HOST = '$MKUDFFS --new-file --bootarea=mbr img.img 4096'
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    ('avdp', 0, 2, 2),
    holds(lambda i: i.d[446:462] == bytes.fromhex('00000100070102040000000000100000')),
    holds(lambda i: i.d[462:510] == bytes(48)),                # one entry only
    holds(lambda i: i.d[510:512] == b'\x55\xaa'),
    holds(lambda i: i.d[440:444] != bytes(4)),                 # disk signature
    holds(lambda i: i.d[:440] == bytes(440)),                  # no boot code
    holds(lambda i: i.d[32769:32774] == b'BEA01'),
]
