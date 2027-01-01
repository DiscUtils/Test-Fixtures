CASE = 'UDF-VAL-BLOCK-003'; ROUTE = 0
HOST = '$MKUDFFS --new-file --blocksize=2048 img.img 4096'
# the found value is the anchor's tag ident (2) when the condition holds, else the function gives 0
def vrs(off, ident):
    return lambda i: 2 if i.d[32769 + off:32774 + off] == ident else 0
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('avdp', 0, 2, lambda i: 2 if len(i.d) == 4096 * 2048 and i.bs == 2048 else 0),
    ('avdp', 0, 2, vrs(0, b'BEA01')),
    ('avdp', 0, 2, vrs(2048, b'NSR03')),
    ('avdp', 0, 2, vrs(4096, b'TEA01')),
    ('avdp', 0, 2, lambda i: 2 if i.d[32769 + 6144:32774 + 6144] == bytes(5) else 0),   # fourth block empty
    ('avdp:256', 0, 2, 2), ('avdp:256', 12, 4, 256),
    ('avdp:N-256', 0, 2, 2), ('avdp:N-256', 12, 4, 3839),
    ('avdp:N', 0, 2, 2), ('avdp:N', 12, 4, 4095),
    # root holds no user files: only the parent FID and mkudffs's lost+found
    ('avdp', 0, 2, lambda i: 2 if {n for _, n, _ in i.fids(*i.lookup(''))} <= {'', 'lost+found'} else 0),
]
