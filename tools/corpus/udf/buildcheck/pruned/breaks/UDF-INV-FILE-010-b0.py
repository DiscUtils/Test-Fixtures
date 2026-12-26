ID = 'UDF-INV-FILE-010'; ELEMENT = 0
BASE = 'UDF-AD-003-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:/f', offset=4, size=4, value=lambda v: v.num('ads:/f', 4, 4) | 0xC0000000)]
SUBJECT = '/f'
NOTE = 'the record names path /a; the base has /f. The base holds 8 bytes of allocation descriptors under type 2, no 20-byte ext_ad: bytes 4-7 are a short_ad position'
