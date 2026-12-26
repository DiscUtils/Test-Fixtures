CASE = 'UDF-STREAM-011'; ROUTE = 0
# 4096 blocks of 2048 (chosen)
HOST = '$MKUDFFS --new-file --media-type=cdrw --udfrev=0x0201 img.img 4096'

def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def nas(i):
    f = i.fsd()
    ref = u(f, 472, 2)
    sd = i.entry(ref, u(f, 468, 4))
    fid = i.fid_in(sd, ref, '*UDF Non-Allocatable Space')[1]
    return fid, i.entry(u(fid, 28, 2), u(fid, 24, 4))
# each check below reads the FSD tag identifier (256) and expects it only when the condition holds
def holds(cond):
    return lambda i: 256 if cond(i) else 0

CHECKS = [
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 42, 1, 2),
    ('fsd', 0, 2, holds(lambda i: nas(i)[0][19] == 27)),                    # name length 27
    ('fsd', 0, 2, holds(lambda i: nas(i)[0][18] == 0x10)),                  # FID characteristics metadata
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 0, 2) == 266)),              # EFE
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 34, 2) & 0x2400 == 0x2400)), # STREAM | SYSTEM
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 34, 2) & 7 == 0)),           # short descriptors
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 56, 8) == 0 and u(nas(i)[1], 212, 4) == 0)),   # length 0, no extents
]
