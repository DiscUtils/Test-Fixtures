CASE = 'UDF-SPACE-019'; ROUTE = 1
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 --space=unalloctable img.img
mount -t udf -o loop,rw img.img /mnt
i=1; while [ $i -le 600 ]; do echo x >/mnt/f$i; i=$((i+1)); done; sync
i=1; while [ $i -le 600 ]; do rm /mnt/f$i; i=$((i+2)); done; sync; umount /mnt
'''
def start(i):
    return le(i.get('pd'), 188)
def use(i):
    return i.block(start(i) + le(i.get('pd'), 60))
def ads(i):
    u = use(i)
    return [(le(u, o), le(u, o + 4)) for o in range(40, 40 + le(u, 36), 8)]
def aed(i):
    return i.block(start(i) + ads(i)[-1][1])
CHECKS = [
    ('pd', 0, 2, holds(lambda i: i.tag_ok(use(i), 263))),
    ('pd', 0, 2, holds(lambda i: ads(i)[-1][0] >> 30 == 3)),        # type 3 chain
    ('pd', 0, 2, holds(lambda i: len(ads(i)) == 251)),              # 250 data descriptors + the type 3
    ('pd', 0, 2, holds(lambda i: i.tag_ok(aed(i), 258))),
    ('pd', 0, 2, holds(lambda i: le(aed(i), 16) == 0)),             # previousAllocExtLocation
    ('pd', 0, 2, holds(lambda i: le(aed(i), 20) >= 8 and le(aed(i), 24) >> 30 == 0 and le(aed(i), 24) != 0)),
]
