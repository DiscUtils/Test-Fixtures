CASE = 'UDF-VRS-012'; ROUTE = 0
HOST = '$MKUDFFS --new-file --blocksize=4096 --udfrev=0x0201 img.img 1024'
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)

def vsd(o, ident):      # volume structure descriptor: type 0, identifier, version 1
    return holds(lambda i: i.d[o:o + 7] == b'\0' + ident + b'\x01')
CHECKS = [
    ('lvd', 212, 4, 4096),
    vsd(32768, b'BEA01'), vsd(36864, b'NSR03'), vsd(40960, b'TEA01'),        # blocks 8, 9, 10
    holds(lambda i: all(i.d[o:o + 2048] == bytes(2048) for o in (34816, 38912, 43008))),   # second halves
    holds(lambda i: i.d[45056:49152] == bytes(4096)),                        # block 11 empty
]
