CASE = 'UDF-VAL-DIR-012'; ROUTE = 0
# the AF_UNIX socket is bound with python3 (the guest sees the host's root)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
mkdir /mnt/d; cd /mnt/d
ln -s target sl; mknod cdev c 1 3; mknod bdev b 7 0; mkfifo ff
python3 -c 'import socket; socket.socket(socket.AF_UNIX).bind("sk")'
cd /; sync; umount /mnt
'''
CHECKS = []
for name, ftype, lea in (('sl', 12, 0), ('cdev', 7, 80), ('bdev', 6, 80), ('ff', 9, 0), ('sk', 10, 0)):
    CHECKS += [('fid:/d/' + name, 18, 1, 0), ('fe:/d/' + name, 27, 1, ftype), ('fe:/d/' + name, 208, 4, lea)]
for name in ('cdev', 'bdev'):
    CHECKS += [('fe:/d/' + name, 240, 4, 12), ('fe:/d/' + name, 244, 1, 1)]
