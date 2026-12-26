CASE = 'UDF-STREAM-012'; ROUTE = 1
# 4096 blocks (chosen), default revision
HOST = '$MKUDFFS --new-file --vat img.img 4096'
CHECKS = [('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('fsd', 464, 16, bytes(16))]
