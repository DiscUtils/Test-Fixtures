CASE = 'UDF-VDS-020'; ROUTE = 0
# img: label, owner and contact set; def: defaults
HOST = """
$MKUDFFS --lvid=CorpusLabel --owner=Owner --contact=Contact --new-file img.img 4096
$MKUDFFS --new-file def.img 4096
"""
def pos4(i):
    return int.from_bytes(i.block(96 + 4)[0:2], 'little')
CHECKS = [
    ('avdp', 20, 4, lambda i: 96 if pos4(i) == 4 else 0),  # IUVD at position 4
    ('avdp', 28, 4, lambda i: i.get('avdp')[28:32] if i.block(int.from_bytes(i.get('avdp')[28:32], 'little') + 4)[0] == 4 else 0),
    ('vds:4', 21, 12, b'*UDF LV Info'),
    ('vds:4', 52, 1, 0),                                   # LVICharset CS0
    ('vds:4', 116, 12, b'\x08CorpusLabel'),
    ('lvd', 84, 12, b'\x08CorpusLabel'), ('fsd', 112, 12, b'\x08CorpusLabel'),
    ('vds:4', 244, 6, b'\x08Owner'), ('vds:4', 316, 8, b'\x08Contact'),
    ('vds:4', 353, 12, b'*Linux UDFFS'),
    ('def!vds:4', 116, 9, b'\x08LinuxUDF'),
    ('def!vds:4', 244, 36, bytes(36)), ('def!vds:4', 280, 36, bytes(36)), ('def!vds:4', 316, 36, bytes(36)),
]
