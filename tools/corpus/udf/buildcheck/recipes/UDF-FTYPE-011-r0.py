CASE = 'UDF-FTYPE-011'; ROUTE = 0
# the socket is bound with python3 (the guest sees the host's root)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
python3 -c 'import socket; socket.socket(socket.AF_UNIX).bind("/mnt/subject")'
sync; umount /mnt
'''
CHECKS = [('fe:/subject', 27, 1, 10), ('fe:/subject', 56, 8, 0)]
