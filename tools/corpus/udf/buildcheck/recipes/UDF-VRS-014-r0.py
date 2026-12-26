CASE = 'UDF-VRS-014'; ROUTE = 0
# 1024 blocks chosen; b.img is the record's 1024-byte variant
HOST = '''
$MKUDFFS --new-file --blocksize=512 --udfrev=0x0201 img.img 1024
$MKUDFFS --new-file --blocksize=1024 --udfrev=0x0201 b.img 1024
'''
CHECKS = [('lvd', 212, 4, 512), ('b!lvd', 212, 4, 1024)]
# blocks 64, 68, 72 at 512 and 32, 34, 36 at 1024 are the same byte offsets
for name in ('', 'b!'):
    for o, ident in ((32768, b'BEA01'), (34816, b'NSR03'), (36864, b'TEA01')):
        CHECKS.append((name + 'avdp', 0, 2, lambda i, o=o, ident=ident: 2 if i.d[o:o + 7] == b'\0' + ident + b'\x01' else 0xFFFF))
