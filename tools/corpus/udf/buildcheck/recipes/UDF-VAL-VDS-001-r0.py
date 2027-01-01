CASE = 'UDF-VAL-VDS-001'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
def at(i, n):
    return int.from_bytes(i.block(n)[0:2], 'little')
CHECKS = [
    ('avdp', 16, 4, 16 * 512), ('avdp', 20, 4, 96),
    ('avdp', 24, 4, 16 * 512), ('avdp', 28, 4, 3936),
]
# main order PVD, LVD, PD, USD, IUVD, TD; the reserve sequence has the same
for k, t in enumerate((1, 6, 5, 7, 4, 8)):
    CHECKS.append(('avdp', 20, 4, lambda i, k=k, t=t: 96 if at(i, 96 + k) == t else 0))
    CHECKS.append(('avdp', 28, 4, lambda i, k=k, t=t: 3936 if at(i, 3936 + k) == t else 0))
    CHECKS.append(('avdp', 28, 4, lambda i, k=k: 3936 if i.block(3936 + k)[16:] == i.block(96 + k)[16:] else 0))
