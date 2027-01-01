CASE = 'UDF-VAL-SYMLINK-001'; ROUTE = 0
# img: default adinicb; ext: the extent form of the route's choice (noadinicb)
GUEST = '''
for p in img:loop ext:loop,noadinicb; do
  f=${p%%:*}.img; truncate -s 4M $f; $MKUDFFS $f
  mount -t udf -o ${p#*:} $f /mnt; ln -s target /mnt/link; sync; umount /mnt
done
'''
D = b'\x05\x07\x00\x00\x08target'
CHECKS = [
    ('fe:/link', 27, 1, 12),      # symlink
    ('fe:/link', 56, 8, 11),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('ext!fe:/link', 27, 1, 12),      # symlink
    ('ext!fe:/link', 56, 8, 11),
    ('ext!fe:/link', 34, 2, ('mask', 6, 0)),     # short_ad or long_ad
    ('ext!nads:/link', 0, 4, 1),
    ('data:/link', 0, 11, D), ('ext!data:/link', 0, 11, D),
]
