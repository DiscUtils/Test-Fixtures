CASE = 'UDF-VDS-030'; ROUTE = 0
# N = 3072 blocks (the route's choice); one image per block size
HOST = '''
for b in 512 1024 2048 4096; do $MKUDFFS --new-file --blocksize=$b b$b.img 3072; done
mv b512.img img.img
'''
CHECKS = []
for name, b in (('', 512), ('b1024!', 1024), ('b2048!', 2048), ('b4096!', 4096)):
    step = max(b, 2048)
    CHECKS += [(name + 'lvd', 212, 4, b), (name + 'rvds:6', 212, 4, b),
               (name + 'avdp', 0, 2, 2), (name + 'avdp:N-256', 0, 2, 2), (name + 'avdp:N', 0, 2, 2)]
    for k, ident in enumerate((b'BEA01', b'NSR03', b'TEA01')):
        o = 32768 + k * step
        CHECKS.append((name + 'avdp', 0, 2, lambda i, o=o, ident=ident: 2 if i.d[o + 1:o + 6] == ident else 0xFFFF))
