CASE = 'UDF-VAL-NAME-009'; ROUTE = 1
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
echo one >tree/plain.txt
echo two >"tree/$(printf 'a\346\227\245\346\234\254')"
echo three >"tree/$(printf 'caf\303\251')"
LC_ALL=C.UTF-8 $GENISOIMAGE -quiet -udf -o img.img tree
'''

CHECKS = [
    holds(lambda i: i.get('fid:/plain.txt')[19] == 10 and i.get('fid:/plain.txt')[38 + le(i.get('fid:/plain.txt'), 36, 2):][:10] == b'\x08plain.txt'),
    holds(lambda i: i.get('fid:/café')[19] == 5 and i.get('fid:/café')[38 + le(i.get('fid:/café'), 36, 2):][:5] == b'\x08caf\xe9'),
    holds(lambda i: i.get('fid:/a日本')[19] == 7 and i.get('fid:/a日本')[38 + le(i.get('fid:/a日本'), 36, 2):][:7] == b'\x10\x00ae\xe5g,'),
]
