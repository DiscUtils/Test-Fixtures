CASE = 'UDF-AD-124'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
python3 -I - <<'EOF'
import os
fd = os.open('/mnt/f', os.O_WRONLY | os.O_CREAT, 0o644)
os.write(fd, b'A' * 4096)                    # append: preallocated tail
os.ftruncate(fd, 65536)                      # past the preallocation, same open file
os.close(fd)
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
    ('fe:/f', 56, 8, 65536),
    claim(lambda i: [a[1] for a in ads(i)[-2:]] == [2, 1]),             # hole, then preallocated
    claim(lambda i: sum(a[2] for a in ads(i)[:-1]) >= 65536),           # type 1 past the size
    ('data:/f', 0, 4096, b'A' * 4096),
]
