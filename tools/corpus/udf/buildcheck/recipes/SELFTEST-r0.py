CASE = 'SELFTEST'; ROUTE = 0
# deliberately wrong: the image has 512-byte blocks, the check expects 4096. Must report not-made.
HOST = 'truncate -s 4M img.img; $MKUDFFS --blocksize=512 img.img'
CHECKS = [('lvd', 212, 4, 4096)]
