CASE = 'UDF-VAL-VRS-002'; ROUTE = 1
BY = 'genisoimage'

def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b):
    n = le(b, 10, 2)
    return csum(b) == b[4] and 16 + n <= len(b) and crc(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)
def sealed(loc, at=0):      # tag checksum and descriptor CRC
    return holds(lambda i: good(i.get(loc)[at:]))
HOST = r'''
mkdir tree
echo one >tree/a.txt
$GENISOIMAGE -quiet -udf -o img.img tree
'''

CHECKS = [
    holds(lambda i: i.d[32768:32775] == bytes([1]) + b'CD001' + b"\x01"),
    holds(lambda i: i.d[34816:34823] == bytes([255]) + b'CD001' + b"\x01"),
    holds(lambda i: i.d[36864:36871] == bytes([0]) + b'BEA01' + b"\x01"),
    holds(lambda i: i.d[38912:38919] == bytes([0]) + b'NSR02' + b"\x01"),
    holds(lambda i: i.d[40960:40967] == bytes([0]) + b'TEA01' + b"\x01"),
    holds(lambda i: i.bs == 2048),
    ('pvd', 0, 2, 1),
    ('lvd', 240, 2, 258),
]
