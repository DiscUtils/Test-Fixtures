CASE = 'UDF-VAL-VDS-014'; ROUTE = 3
HOST = 'n=$(printf \'A%.0s\' $(seq 126)); $MKUDFFS --lvid="$n" --new-file img.img 1024'
want = b'\x08' + b'A' * 126 + b'\x7f'
CHECKS = [
    ('lvd', 84, 128, want),
    ('vds:4', 116, 128, want),    # IUVD LVInformation logicalVolIdent
    ('fsd', 112, 128, want),
]
