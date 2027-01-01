CASE = 'UDF-VAL-VRS-007'; ROUTE = 0
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
truncate -s 16793600 img.img
$MKUDFFS --blocksize=2048 --udfrev=0x0201 --startblock=4100 img.img 8200
# 4080 slots written raw: one editor call per slot would be too slow
python3 -I - <<'PYEOF'
d = bytearray(open('img.img', 'rb').read())
for k in range(4079):
    d[32768 + 2048 * k:32775 + 2048 * k] = b'\0BEA01\1'
d[8386560:8386567] = b'\0NSR03\1'
open('img.img', 'wb').write(d)
PYEOF
'''
def le_(b):
    return int.from_bytes(b, 'little')
def okn(cond):     # block 256 is empty here: the anchor is at the last block
    return ('avdp:N', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    okn(lambda i: len(i.d) == 16793600),
    okn(lambda i: all(i.d[32768 + 2048 * k:32775 + 2048 * k] == b'\0BEA01\1' for k in range(4079))),
    okn(lambda i: i.d[8386560:8386567] == b'\0NSR03\1'),
    okn(lambda i: not any(i.d[:32768]) and not any(i.d[8388608:4100 * 2048])),
    ('avdp:N', 12, 4, 8199), ('lvd', 212, 4, 2048),
    ('avdp:N', 20, 4, lambda i: max(le_(i.avdp('N')[20:24]), 4100)),       # main VDS past the scan limit
    ('pd', 188, 4, lambda i: max(le_(i.get('pd')[188:192]), 4100)),
]
