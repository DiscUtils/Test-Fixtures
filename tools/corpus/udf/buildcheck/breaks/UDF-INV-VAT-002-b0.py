ID = 'UDF-INV-VAT-002'; ELEMENT = 0
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=0, size=2, value=lambda v: v.num('vatfe', 56, 8) + 1, old=152)]
