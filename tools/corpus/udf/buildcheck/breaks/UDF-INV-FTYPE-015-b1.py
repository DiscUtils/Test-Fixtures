ID = 'UDF-INV-FTYPE-015'; ELEMENT = 1
BASE = 'UDF-FTYPE-013-r1'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:/subject', offset=0, size=4, value=lambda v: v.num('ads:/subject', 0, 4) | 0x80000000, old=11)]
SUBJECT = '/subject'
