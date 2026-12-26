CASE = 'UDF-VRS-002'; ROUTE = 0
# revision 0x0102 chosen; --media-type before --udfrev, 1024 blocks chosen
HOST = '$MKUDFFS --new-file --blocksize=2048 --media-type=hd --udfrev=0x0102 img.img 1024'
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)

def vsd(o, ident):      # volume structure descriptor: type 0, identifier, version 1
    return holds(lambda i: i.d[o:o + 7] == b'\0' + ident + b'\x01')
CHECKS = [
    vsd(32768, b'BEA01'), vsd(34816, b'NSR02'), vsd(36864, b'TEA01'),
    ('pd', 25, 6, b'+NSR02'),
]
