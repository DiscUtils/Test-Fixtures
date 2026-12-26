CASE = 'UDF-SPACE-071'; ROUTE = 0
WRITER = ('linux@2.6.37',)
# The route names v3.1, which is not among the releases; 2.6.37 is inside the record's range (v2.6.34 to v4.1) of this form.
# --blocksize=2048, the 2.6 mount's default; 4 MiB and the file sizes are choices.
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --space=unalloctable --blocksize=2048 img.img
'''
JOB = '''
mount @D1 /mnt udf -
fill /mnt/keep 6144 A
fill /mnt/gone 6144 0
sync
rm /mnt/gone
sync
umount /mnt
'''

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

def hdr(i, o):
    p = i.get('pd')
    return i.block(le(p, 188) + le(p, o + 4))

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def t(i):
    return hdr(i, 56)
CHECKS = [
    ok(lambda i: le(t(i), 0, 2) == 263),      # unallocated space entry
    ok(lambda i: le(t(i), 2, 2) == 0),        # tag version 0
    ok(lambda i: t(i)[16:36] == bytes(20)),   # zeroed ICB tag
    ok(lambda i: le(t(i), 12) == le(i.get('pd'), 60)),   # tag location set
    ok(lambda i: le(t(i), 10, 2) > 0),        # CRC length set
]
