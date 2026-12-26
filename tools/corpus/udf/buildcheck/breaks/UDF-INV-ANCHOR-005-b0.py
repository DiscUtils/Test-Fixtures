ID = 'UDF-INV-ANCHOR-005'; ELEMENT = 0
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'


def pvd_at_256(v):
    d = bytearray(v.num('pvd', 0, 512).to_bytes(512, 'little'))
    d[12:16] = (256).to_bytes(4, 'little')
    d[4] = (sum(d[0:4]) + sum(d[5:16])) & 0xFF
    return bytes(d)


EDITS = [dict(at='avdp:256', offset=0, size=512, value=pvd_at_256)]
CONTROL = [dict(at='avdp:' + n, offset=4, size=1, value=lambda v, n=n: v.num('avdp:' + n, 4, 1) + 1 & 0xFF) for n in ('N-256', 'N')]
