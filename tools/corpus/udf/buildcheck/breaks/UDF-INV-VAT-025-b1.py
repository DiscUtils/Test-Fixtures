ID = 'UDF-INV-VAT-025'; ELEMENT = 1
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=132, size=4, value=lambda v: v.num('vatfe', 12, 4) + 1, old=0xFFFFFFFF)]
