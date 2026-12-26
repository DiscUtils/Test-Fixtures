CASE = 'UDF-SPACE-070'; ROUTE = 0
WRITER = ('linux@2.6.12',)
# 4 MiB and the file sizes are choices; --blocksize=2048 as the record says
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
    ok(lambda i: le(t(i), 0, 2) == 261),      # rewritten in File Entry form
    ok(lambda i: t(i)[27] == 0),              # ICB file type 0
    ok(lambda i: le(t(i), 168) == 0 and le(t(i), 172) > 0),
    ok(lambda i: le(t(i), 176) != 0),         # allocation descriptors at offset 176
    ('data:/keep', 0, 6144, b'A' * 6144),
]
