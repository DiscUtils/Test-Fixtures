ID = 'UDF-INV-SPARING-029'; ELEMENT = 0
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='st:0+56', offset=0, size=4, value=0x20, old=0xFFFFFFFF),
         dict(at='st:0+56', offset=8, size=4, value=0x40, old=0xFFFFFFFF),
         dict(at='st:0+56', offset=12, size=4, value=lambda v: v.num('st:0', 60)),
         dict(at='st:1+56', offset=0, size=4, value=0x20, old=0xFFFFFFFF),
         dict(at='st:1+56', offset=8, size=4, value=0x40, old=0xFFFFFFFF),
         dict(at='st:1+56', offset=12, size=4, value=lambda v: v.num('st:1', 60))]
