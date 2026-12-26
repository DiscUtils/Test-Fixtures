ID = 'UDF-INV-FID-044'; ELEMENT = 0
BASE = 'UDF-FID-044-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=56, size=8, value=lambda v: v.num('fe:/', 56, 8) + 4),
         dict(at='fe:/', offset=64, size=8, value=lambda v: v.num('fe:/', 64, 8) + 4),
         dict(at='ad:/:0', offset=0, size=4, value=lambda v: v.num('ad:/:0', 0, 4) + 4)]
SUBJECT = '/f03'
SAYS = ['/:size']
