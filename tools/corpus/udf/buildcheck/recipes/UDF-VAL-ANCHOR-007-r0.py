# DOUBT the bytes are heap content the build does not control; the record says they are often zero
# MALLOC_PERTURB_ makes glibc fill what malloc returns: nonzero bytes here are bytes the writer never set
CASE = 'UDF-VAL-ANCHOR-007'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = r'''
truncate -s 8M img.img; MALLOC_PERTURB_=165 $MKUDFFS --blocksize=2048 img.img
'''
def anchors(i):
    return [b for b in (i.block(n) for n in (256, i.nblocks - 257, i.nblocks - 1)) if i.tag_ok(b, 2)]
CHECKS = [
    ('avdp', 0, 2, 2),
    # some anchor has a nonzero reserved byte (all zero = the form is not held)
    ('avdp', 0, 2, lambda i: 2 if any(any(b[32:512]) for b in anchors(i)) else 0xDEAD),
]
