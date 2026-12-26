ID = 'UDF-INV-SPARING-021'; ELEMENT = 2
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'recompute'
def outside(v):
    return (v.num('pd', 192) + 31) // 32 * 32
EDITS = [dict(at='st:0+56', offset=0, size=4, value=outside, old=0xFFFFFFFF),
         dict(at='st:1+56', offset=0, size=4, value=outside, old=0xFFFFFFFF)]
