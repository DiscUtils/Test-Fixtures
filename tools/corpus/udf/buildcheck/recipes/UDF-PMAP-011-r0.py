CASE = 'UDF-PMAP-011'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = '''
for b in 512 1024 2048 4096; do $MKUDFFS --media-type=hd --blocksize=$b --new-file b$b.img 4096; done
'''
def fsdblock(i):
    return le(i.get('lvd'), 252)
CHECKS = []
for b in (512, 1024, 2048, 4096):
    p = 'b%d!' % b
    CHECKS += [
        (p + 'lvd', 212, 4, b),
        (p + 'pd', 188, 4, ('ne', 0)),       # nonzero partition start
        (p + 'pmap:0', 0, 1, 1),
        (p + 'fsd', 12, 4, fsdblock),        # tag location = logical block; found at start + block
        (p + 'fe:/', 0, 2, 266),
        (p + 'fe:/', 12, 4, lambda i: le(i.get('fsd'), 404)),
    ]
