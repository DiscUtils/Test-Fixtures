CASE = 'UDF-BASE-020'; ROUTE = 0
# image of 1024 blocks (the route asks at least 770)
HOST = '$MKUDFFS --new-file --blocksize=2048 --media-type=hd img.img 1024'
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)

def vsd(o, ident):      # volume structure descriptor: type 0, identifier, version 1
    return holds(lambda i: i.d[o:o + 7] == b'\0' + ident + b'\x01')
CHECKS = [
    vsd(32768, b'BEA01'), vsd(34816, b'NSR03'), vsd(36864, b'TEA01'),
    holds(lambda i: i.d[38912:40960] == bytes(2048)),     # one empty block
    ('avdp', 20, 4, 96),                                  # main VDS at block 96
    ('pd', 25, 6, b'+NSR03'),
]
