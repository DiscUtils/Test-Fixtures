ID = 'UDF-INV-VAT-003'; ELEMENT = 0
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=404, size=4, value=lambda v: (v.num('vatfe', 56, 8) - v.num('vat', 0, 2)) // 4)]
