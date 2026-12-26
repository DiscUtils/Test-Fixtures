ID = 'UDF-INV-FSD-005'; ELEMENT = 1
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
def tagsum(v):
    c = v.num('fsd', 8, 2)
    n = c ^ 0xFFFF
    return (v.num('fsd', 4, 1) - (c & 0xFF) - (c >> 8) + (n & 0xFF) + (n >> 8)) & 0xFF
EDITS = [dict(at='fsd', offset=8, size=2, value=lambda v: v.num('fsd', 8, 2) ^ 0xFFFF),
         dict(at='fsd', offset=4, size=1, value=tagsum)]
