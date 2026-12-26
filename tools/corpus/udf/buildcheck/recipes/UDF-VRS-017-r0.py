CASE = 'UDF-VRS-017'; ROUTE = 0
# c.img is for the checks only: img.img with a copy of the session anchor (block 1280) put at block 256,
# tagLocation and tag checksum rewritten, because the reader finds its anchor at block 256. img.img is not changed.
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 --udfrev=0x0201 --startblock=1024 img.img 4096
python3 -I - <<'EOF'
d = bytearray(open('img.img', 'rb').read())
b = d[1280 * 2048:1280 * 2048 + 2048]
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
    holds(lambda i: len(i.d) == 8388608),
    holds(lambda i: le(i.block(1280)[0:2]) == 2 and le(i.block(1280)[12:16]) == 1280),     # anchor at start + 256
    ('c!avdp:N-256', 12, 4, 3839), ('c!avdp:N', 12, 4, 4095),
    vsd(2129920, b'BEA01'), vsd(2131968, b'NSR03'), vsd(2134016, b'TEA01'),
    # blocks 0 to start - 1 zero (block 256 is the check copy's own)
    holds(lambda i: not any(i.d[:256 * 2048]) and not any(i.d[257 * 2048:1024 * 2048])),
    ('c!lvd', 212, 4, 2048),
    ('c!pd', 188, 4, lambda i: max(le(i.get('pd')[188:192]), 1024)),       # absolute block numbers
]
