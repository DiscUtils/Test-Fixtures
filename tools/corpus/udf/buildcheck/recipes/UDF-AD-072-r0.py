CASE = 'UDF-AD-072'; ROUTE = 0
WRITER = ('linux@4.4',)
# the record's two kernels in turn on one image: HOST boots the pinned 7.3 kernel, then 4.4 (vm-run.sh)
# choices: 512-byte blocks (a small Unallocated Space Entry and AED), files of 1024 bytes, 300 of them
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd --space=unalloctable img.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec '
mount -t udf /dev/vda /mnt
i=100; while [ $i -lt 400 ]; do head -c 1024 /dev/zero | tr "\0" A >/mnt/f$i; i=$((i+1)); done; sync
i=101; while [ $i -lt 250 ]; do rm /mnt/f$i; i=$((i+2)); done
sync; umount /mnt'
/opt/corpus/vm/vm-run.sh --kernel 4.4-all --disk img.img -- sh -ec '
mount -t udf /dev/vda /mnt
i=251; while [ $i -lt 400 ]; do rm /mnt/f$i; i=$((i+2)); done
sync; umount /mnt'
'''
def aeds(i):
    # allocation extent descriptors (tag 258) with a back pointer and stale bytes past their descriptors
    hit = []
    for n in range(i.nblocks):
        b = i.block(n)
        if int.from_bytes(b[:2], 'little') == 258 and i.tag_ok(b):
            back, length = int.from_bytes(b[16:20], 'little'), int.from_bytes(b[20:24], 'little')
            if back and any(b[24 + length:]):
                hit.append(n)
    return 2 if hit else 0
CHECKS = [('avdp', 0, 2, aeds)]
