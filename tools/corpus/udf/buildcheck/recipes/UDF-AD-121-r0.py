CASE = 'UDF-AD-121'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
python3 -I - <<'EOF'
import mmap
f = open('/mnt/f', 'w+b')
f.truncate(5000)
m = mmap.mmap(f.fileno(), 5000)
m[4500] = ord('A')
m.close(); f.close()                         # no msync
EOF
sync; umount /mnt
'''
def claim(cond):
    # the FE/EFE tag identifier when cond holds, else a value that never matches (expected 'adde' in a failure)
    return ('fe:/f', 0, 2, lambda i: int.from_bytes(i.get('fe:/f')[0:2], 'little') if cond(i) else 0xDEAD)
def ads(i):
    # (raw, type, length, partition, block) of /f
    return i.ads(*i.lookup('f'))
CHECKS = [
    ('fe:/f', 56, 8, 5000),
    ('ad:/f:0', 0, 4, 0x80000000 | 4096),     # hole
    ('ad:/f:1', 0, 4, 2048),                  # recorded, runs past 5000
    claim(lambda i: len(ads(i)) >= 3 and all(a[1] == 1 for a in ads(i)[2:])),   # preallocated, last
    ('data:/f', 0, 5000, bytes(4500) + b'A' + bytes(499)),
]
