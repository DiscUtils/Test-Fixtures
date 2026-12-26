CASE = 'UDF-ANCHOR-025'; ROUTE = 0
HOST = '''
truncate -s $((8192 * 512)) a.img; $MKUDFFS --blocksize=512 a.img
truncate -s $((4096 * 4096)) b.img; $MKUDFFS --blocksize=4096 b.img
'''
# the anchor is at block 256 (byte 256*B) and its tagLocation is 256
CHECKS = [(i + '!avdp', o, s, v) for i in ('a', 'b') for o, s, v in ((0, 2, 2), (12, 4, 256))]
CHECKS += [('a!lvd', 212, 4, 512), ('b!lvd', 212, 4, 4096)]
