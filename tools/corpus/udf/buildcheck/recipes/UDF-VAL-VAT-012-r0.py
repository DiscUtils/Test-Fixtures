CASE = 'UDF-VAL-VAT-012'; ROUTE = 0
WRITER = ('udftools@1.3',)
# 4096 blocks of 2048 bytes (the record's choice); mkudffs 1.3 has no --new-file
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=cdr img.img 4096'
# NOT CHECKED the VAT lists its own block as an entry (the value it holds for it is not stated)

def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')

# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def rootrefs(i):
    return [le(raw, 28, 2) for _, _, raw in i.fids(*i.lookup('/'))]
CHECKS = [
    ok(lambda i: i.vatfe() == i.block(i.nblocks - 1)),            # VAT entry in the last block
    ('vatfe', 12, 4, 0),                                          # tag location 0
    ok(lambda i: le(i.get('pd'), 188) + le(i.get('pd'), 192) <= i.nblocks - 1),   # outside the partition
    ('pmap:0', 0, 1, 1), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('lvd', 256, 2, 0),                                           # FSD partition reference
    ('fsd', 408, 2, 0),                                           # root ICB partition reference
    ok(lambda i: set(rootrefs(i)) == {0}),                        # FIDs
    ('vat', 144, 2, 0x0201), ('vat', 146, 2, 0x0201), ('vat', 148, 2, 0x0201),
    ('vat', 4, 9, b'\x08LinuxUDF'),
]
