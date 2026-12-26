CASE = 'UDF-STREAM-009'; ROUTE = 0
# the route gives no options; its how and requires say revision 1.50. 4 MiB (chosen)
HOST = 'truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img'
CHECKS = [('fsd', 464, 16, bytes(16))]
