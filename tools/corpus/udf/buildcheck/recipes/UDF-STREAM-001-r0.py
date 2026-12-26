CASE = 'UDF-STREAM-001'; ROUTE = 0
# default options; 4 MiB (chosen). The record's conditional field edit is not applied: the run shows whether mkudffs leaves 152 zero.
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [
    ('fe:/', 0, 2, 266),                  # EFE root at the default revision 2.01
    ('fe:/', 152, 16, bytes(16)),         # stream directory ICB of zero length
]
