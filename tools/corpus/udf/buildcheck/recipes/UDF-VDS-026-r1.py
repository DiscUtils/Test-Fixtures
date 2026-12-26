CASE = 'UDF-VDS-026'; ROUTE = 1
HOST = '$MKUDFFS --new-file --space=unalloctable img.img 3072'
def use(i):             # the Unallocated Space Entry at partition block 0
    return i.block(i.pstart(0))
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    ('pd', 56, 4, 512), ('pd', 60, 4, 0),          # unallocSpaceTable: extLength 512, extPosition 0
    ('pd', 64, 8, 0),                              # no unallocated space bitmap
    ('pd', 80, 16, 0),                             # no freed table or bitmap
    ('rvds:5', 56, 4, 512), ('rvds:5', 60, 4, 0), ('rvds:5', 64, 8, 0),
    holds(lambda i: int.from_bytes(use(i)[0:2], 'little') == 263),
    holds(lambda i: use(i)[27] == 1),                                   # file type 1
    holds(lambda i: int.from_bytes(use(i)[20:22], 'little') == 4),      # strategy 4
    holds(lambda i: use(i)[34] & 7 == 0),                               # short_ad
]
