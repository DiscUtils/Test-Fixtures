ID = 'UDF-INV-VDS-007'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
def checksum(v, at):
    c, t = v.num(at, 8, 2), v.num(at, 4, 1)
    n = c ^ 0xFFFF
    return (t - (c & 0xFF) - (c >> 8) + (n & 0xFF) + (n >> 8)) & 0xFF

def both(at):
    return [dict(at=at, offset=8, size=2, value=lambda v: v.num(at, 8, 2) ^ 0xFFFF),
            dict(at=at, offset=4, size=1, value=lambda v: checksum(v, at))]

EDITS = both('pvd')
CONTROL = both('rpvd')
