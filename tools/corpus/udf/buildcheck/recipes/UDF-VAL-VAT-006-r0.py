CASE = 'UDF-VAL-VAT-006'; ROUTE = 0
# sess.img is the session alone (block n of it is block 1024 + n); img.img has the 1024 blocks prepended.
SESSION = {'img': 1024}
HOST = """
$MKUDFFS --new-file --vat --startblock=1024 sess.img 4096
{ head -c 524288 /dev/zero; cat sess.img; } >img.img
"""
def le(b):
    return int.from_bytes(b, 'little')
def rel(i):
    e = i.vatentries()
    return all(le(e[o:o + 4]) < 1024 for o in range(0, len(e), 4))
CHECKS = [
    ('avdp', 12, 4, 1280),                           # tag location stays absolute
    ('avdp', 0, 2, lambda i: 2 if le(i.get('pd')[188:192]) > 1024 else 0),   # partition start absolute
    ('avdp', 0, 2, lambda i: 2 if rel(i) else 0),    # VAT entries partition-relative
    ('vatfe', 0, 16, lambda i: i.block(i.nblocks - 1)[:16]),   # VAT file entry is the last block
    ('pmap:1', 0, 1, 2),
]
# NOT CHECKED the mount with session=1024
