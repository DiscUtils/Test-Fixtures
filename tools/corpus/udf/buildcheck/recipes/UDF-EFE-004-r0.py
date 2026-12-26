CASE = 'UDF-EFE-004'; ROUTE = 0
# 4096 blocks (choice)
HOST = '$MKUDFFS --new-file --ad=inicb img.img 4096'
def fidbytes(i):
    return sum(len(raw) for _, _, raw in i.fids(*i.lookup('')))
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 56, 8, lambda i: fidbytes(i)),
    ('fe:/', 212, 4, lambda i: fidbytes(i)),
    # FIDs follow the EAs inside the EFE: the first FID tag (257) sits at 216 + L_EA
    ('fe:/', 0, 2, lambda i: 266 if i.get('fe:/')[216 + int.from_bytes(i.get('fe:/')[208:212], 'little'):][:2] == b'\x01\x01' else 0),
]
