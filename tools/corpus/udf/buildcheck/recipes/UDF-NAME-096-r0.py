CASE = 'UDF-NAME-096'; ROUTE = 0
# the converter overruns a 256-byte kernel buffer: the 4.4 kernel panics on it, 3.10 (same range, up to v4.4) goes on
WRITER = ('linux@3.10',)
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 img.img
mount -t udf -o loop,utf8 img.img /mnt
n=$(printf '\\304\\200'); i=0; while [ $i -lt 127 ]; do n=${n}a; i=$((i+1)); done
: >"/mnt/$n"; sync; umount /mnt
'''
def find(i):
    # the FID whose CRC length is 280 (the parser's own walk stops at the wrong lengthFileIdent)
    d = i.filedata(*i.lookup('/'))
    for o in range(0, len(d) - 38, 4):
        if d[o:o + 2] == b'\x01\x01' and d[o + 10:o + 12] == (280).to_bytes(2, 'little'):
            return d[o:o + 296]
    return b''
def field(off, n):
    return lambda i: int.from_bytes(find(i)[off:off + n], 'little') if find(i) else 0
def shape(i):
    r = find(i)
    ok = len(r) == 296 and r[19] == 1 and r[38 + int.from_bytes(r[36:38], 'little')] == 0x10
    return 266 if ok else 0                        # 296 bytes, lengthFileIdent 1, identifier byte 10
def rest(i):
    r = find(i)                                    # identifier: 10, U+0100, 127 'a' in 16 bits; then zero
    return 266 if r[38:295] == b'\x10\x01\x00' + b'\x00a' * 127 and r[295:] == b'\x00' else 0
CHECKS = [('fe:/', 0, 2, shape)]
