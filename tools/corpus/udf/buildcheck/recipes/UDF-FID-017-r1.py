CASE = 'UDF-FID-017'; ROUTE = 1
HOST = '$MKUDFFS --udfrev=0x0201 --blocksize=2048 --vat --new-file img.img 4096'
def rootfe(i):
    return i.lookup('/')[0]
CHECKS = [
    ('fid:/', 20, 4, 2048),                  # icb extLength
    ('fid:/', 24, 4, lambda i: int.from_bytes(i.fsd()[404:408], 'little')),   # the root's block
    ('fid:/', 28, 2, 1),                     # partition reference
    ('fid:/', 30, 2, 0),                     # impUse flags
    ('fid:/', 32, 4, lambda i: int.from_bytes(rootfe(i)[200:204], 'little')),   # low 32 bits of uniqueID (EFE)
    ('fe:/', 0, 2, 266),                     # revision 2.01 writes the EFE
]
