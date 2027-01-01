CASE = 'UDF-VAL-VDS-014'; ROUTE = 4
# 63 x U+0100 as UTF-8 (c4 80); --utf8 is the first argument
HOST = 'n=$(printf \'\\304\\200%.0s\' $(seq 63)); $MKUDFFS --utf8 --lvid="$n" --new-file img.img 1024'
want = b'\x10' + b'\x01\x00' * 63 + b'\x7f'
CHECKS = [('lvd', 84, 128, want)]
