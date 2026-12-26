CASE = 'UDF-SPACE-271'; ROUTE = 0
# 8 files of 8 blocks (512-byte blocks), synced one by one; the 1st, 3rd, 5th and 7th deleted
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img
mount -t udf -o loop img.img /mnt
for n in 1 2 3 4 5 6 7 8; do head -c 4096 /dev/zero | tr '\\0' A >/mnt/f$n; sync; done
rm /mnt/f1 /mnt/f3 /mnt/f5 /mnt/f7
sync; umount /mnt
'''
def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def table(i):
    pd = i.get('pd')
    return i.block(u(pd, 188, 4) + u(pd, 60, 4))
def types(i):
    b = table(i)
    size = 8 if u(b, 34, 2) & 7 == 0 else 16
    return {u(b, 40 + k, 4) >> 30 for k in range(0, u(b, 36, 4), size) if u(b, 40 + k, 4)}
CHECKS = [
    ('pd', 56, 4, ('ne', 0)),      # unallocated space table
    ('pd', 64, 4, 0),              # no bitmap
    # the PD tag identifier (5) is expected only if the condition holds, else 0
    ('pd', 0, 2, lambda i: 5 if u(table(i), 0, 2) == 263 else 0),
    ('pd', 0, 2, lambda i: 5 if 0 in types(i) else 0),   # a type 0 free extent
    ('pd', 0, 2, lambda i: 5 if 1 in types(i) else 0),   # beside type 1
]
