CASE = 'UDF-STREAM-012'; ROUTE = 0
# 8192 blocks (chosen)
HOST = '$MKUDFFS --new-file --udfrev=0x0150 img.img 8192'
CHECKS = [('lvd', 240, 2, 0x0150), ('fsd', 464, 16, bytes(16))]
