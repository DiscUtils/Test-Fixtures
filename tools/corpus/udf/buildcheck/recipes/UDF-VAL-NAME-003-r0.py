CASE = 'UDF-VAL-NAME-003'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
a=$(printf 'a%.0s' $(seq 254)); u=$(printf '\304\200%.0s' $(seq 127))
echo eight >"/mnt/$a"; echo sixteen >"/mnt/$u"
sync; umount /mnt
'''
A = '/' + 'a' * 254
U = '/' + '\u0100' * 127
I8 = b'\x08' + b'a' * 254
I16 = b'\x10' + b'\x01\x00' * 127
CHECKS = []
for p, ident, text in ((A, I8, b'eight\n'), (U, I16, b'sixteen\n')):
    CHECKS += [('fid:' + p, 36, 2, 0), ('fid:' + p, 19, 1, 255), ('fid:' + p, 38, 255, ident),
               ('fid:' + p, 293, 3, bytes(3)),      # FID padded to 296
               ('data:' + p, 0, len(text), text)]
