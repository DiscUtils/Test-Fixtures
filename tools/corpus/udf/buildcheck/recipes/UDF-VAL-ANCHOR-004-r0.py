CASE = 'UDF-VAL-ANCHOR-004'; ROUTE = 0
# the reader needs an anchor at block 256, which this volume has not: view.img is blocks 0..256 of an ordinary
# image followed by the whole of img.img, so block n of img.img is block 257+n of view.img
HOST = '''
truncate -s 2097152 img.img; $MKUDFFS --blocksize=512 --startblock=2048 img.img 4096
truncate -s 4M ref.img; $MKUDFFS --blocksize=512 ref.img
dd if=ref.img of=view.img bs=512 count=257 2>/dev/null; cat img.img >>view.img
'''
def blk(i, n):
    return i.block(257 + n)
def holds(cond):
    # the AVDP tag identifier (2) of view.img is expected only if the condition holds, else 0
    return ('view!avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    holds(lambda i: i.nblocks == 257 + 4096),
    holds(lambda i: i.tag_ok(blk(i, 2304), 2)),        # anchor at session start + 256
    holds(lambda i: i.tag_ok(blk(i, 4095), 2)),        # last block
    holds(lambda i: blk(i, 2304)[16:32] == blk(i, 4095)[16:32]),
    holds(lambda i: not i.tag_ok(blk(i, 256), 2)),
    holds(lambda i: not i.tag_ok(blk(i, 3839), 2)),    # no N-257 anchor
    holds(lambda i: blk(i, 2112)[1:6] == b'BEA01'),    # VRS at 32768 + 2048 blocks
    holds(lambda i: blk(i, 2116)[1:5] == b'NSR0'),
    holds(lambda i: blk(i, 64)[1:6] != b'BEA01'),      # none at byte 32768
]
