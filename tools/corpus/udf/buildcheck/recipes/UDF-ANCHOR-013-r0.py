CASE = 'UDF-ANCHOR-013'; ROUTE = 0
# 4096 blocks as the record says; --new-file creates the image
HOST = '$MKUDFFS --new-file --blocksize=2048 img.img 4096'
CHECKS = []
for a in ('avdp:256', 'avdp:N-256', 'avdp:N'):
    CHECKS += [(a, 0, 2, 2), (a, 16, 4, 32768), (a, 20, 4, 96)]
CHECKS += [('avdp:256', 24, 4, ('ne', 0))]                # RVDS present
# VDS order PVD, LVD, PD, USD, IUVD, TD at offsets 0..5 of block 96
for k, t in enumerate((1, 6, 5, 7, 4, 8)):
    CHECKS.append(('avdp', 0, 2, lambda i, k=k, t=t: 2 if int.from_bytes(i.block(96 + k)[:2], 'little') == t else 0))
