CASE = 'UDF-FID-017'; ROUTE = 2
HOST = 'truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --strategy=4096 img.img'
def rootfe(i):
    return i.lookup('/')[0]
CHECKS = [
    ('fid:/', 20, 4, 4096),                  # icb extLength
    ('fid:/', 24, 4, lambda i: int.from_bytes(i.fsd()[404:408], 'little')),   # the root's block
    ('fid:/', 28, 2, 0),                     # partition reference
    ('fid:/', 30, 2, 0),                     # impUse flags
    ('fid:/', 32, 4, lambda i: int.from_bytes(rootfe(i)[160:164], 'little')),   # low 32 bits of uniqueID (FE)
    ('fe:/', 0, 2, 261),                     # revision 1.50 writes the FE
    ('fe:/', 20, 2, 4096),                   # ICB strategy type
]
