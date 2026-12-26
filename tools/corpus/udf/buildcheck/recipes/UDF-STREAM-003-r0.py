CASE = 'UDF-STREAM-003'; ROUTE = 0
# The route gives no options but says sparable media and requires dvdrw and 0x0201: those, media type first. 8 MiB (chosen)
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=dvdrw --udfrev=0x0201 img.img'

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
    ('fsd', 0, 2, holds(lambda i: nas(i)[0][18] == 0x10)),                 # FID characteristics
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 0, 2) == 266)),             # an EFE
    ('fsd', 0, 2, holds(lambda i: u(nas(i)[1], 34, 2) & 0x2400 == 0x2400)),  # STREAM | SYSTEM
]
