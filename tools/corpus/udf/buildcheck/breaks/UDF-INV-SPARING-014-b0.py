ID = 'UDF-INV-SPARING-014'; ELEMENT = 0
BASE = 'UDF-SPARING-006-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='st:0+56', offset=4, size=4, value=lambda v: v.num('pd', 188, 4)),
         dict(at='st:1+56', offset=4, size=4, value=lambda v: v.num('pd', 188, 4), extra='how: repeat for sparing table 1')]
