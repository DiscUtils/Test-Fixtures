CASE = 'UDF-VAL-DIR-009'; ROUTE = 0
# img.img: the stream ends exactly at the second block's end; b.img: the trailing-zero variant (last file omitted)
# the 13-character name is 13 x 'n'; 'f01' gets 4096 bytes of 'A'
GUEST = '''
for n in img b; do
truncate -s 4M $n.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short $n.img
mount -t udf -o loop $n.img /mnt
for i in $(seq -w 1 45); do : >/mnt/f$i; done; sync
head -c 4096 /dev/zero | tr '\\0' A >/mnt/f01; sync
for i in $(seq 46 91); do : >/mnt/f$i; done
if [ $n = img ]; then : >/mnt/nnnnnnnnnnnnn; fi
sync; umount /mnt
done
'''
def tail_zero(i):
    ads = i.ads(*i.lookup('/'))
    last = i.pblock(ads[-1][3], ads[-1][4])
    return 4044 if not any(last[4044 - 2048:]) else 0
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)), ('nads:/', 0, 4, 2), ('fe:/', 56, 8, 4096),
    ('fidpos:/nnnnnnnnnnnnn', 0, 8, 4044), ('fid:/nnnnnnnnnnnnn', 19, 1, 14),
    ('b!nads:/', 0, 4, 2), ('b!fe:/', 56, 8, 4044), ('b!fidpos:/f91', 0, 8, 4000),
    ('b!fe:/', 56, 4, tail_zero),                       # the rest of block 1 is zero
]
