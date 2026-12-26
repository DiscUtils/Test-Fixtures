CASE = 'UDF-EFE-004'; ROUTE = 2
# 4096 blocks (choice)
HOST = '$MKUDFFS --new-file --ad=long img.img 4096'
def fidbytes(i):
    return sum(len(raw) for _, _, raw in i.fids(*i.lookup('')))
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 1)),
    ('fe:/', 56, 8, lambda i: fidbytes(i)),
    ('fe:/', 212, 4, 16),
    ('nads:/', 0, 4, 1),
    ('ad:/:0', 0, 4, lambda i: fidbytes(i)),
]
