CASE = 'UDF-VAL-VRS-010'; ROUTE = 0
# c.img is for the checks only: img.img with a copy of the session anchor (block 4352) put at block 256,
# tagLocation and tag checksum rewritten, because the reader finds its anchor at block 256. img.img is not changed.
HOST = '''
truncate -s 16777216 img.img
$MKUDFFS --blocksize=2048 --udfrev=0x0201 --startblock=4096 img.img 8192
python3 -I - <<'EOF'
d = bytearray(open('img.img', 'rb').read())
b = d[4352 * 2048:4352 * 2048 + 2048]
b[12:16] = (256).to_bytes(4, 'little')
b[4] = (sum(b[:16]) - b[4]) & 255
d[256 * 2048:257 * 2048] = b
open('c.img', 'wb').write(d)
EOF
'''
def le(b):
    return int.from_bytes(b, 'little')
def holds(cond):
    return ('c!avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)

def vsd(o, ident):      # volume structure descriptor: type 0, identifier, version 1
    return holds(lambda i: i.d[o:o + 7] == b'\0' + ident + b'\x01')
CHECKS = [
    holds(lambda i: len(i.d) == 16777216),
    holds(lambda i: le(i.block(4352)[0:2]) == 2 and le(i.block(4352)[12:16]) == 4352),     # anchor at start + 256
    ('c!avdp:N-256', 12, 4, 7935), ('c!avdp:N', 12, 4, 8191),
    vsd(8421376, b'BEA01'), vsd(8423424, b'NSR03'), vsd(8425472, b'TEA01'),
    # blocks 0 to start - 1 zero (block 256 is the check copy's own)
    holds(lambda i: not any(i.d[:256 * 2048]) and not any(i.d[257 * 2048:4096 * 2048])),
    ('c!lvd', 212, 4, 2048),
    ('c!pd', 188, 4, lambda i: max(le(i.get('pd')[188:192]), 4096)),       # absolute block numbers
]
