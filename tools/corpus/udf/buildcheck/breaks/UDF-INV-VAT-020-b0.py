ID = 'UDF-INV-VAT-020'; ELEMENT = 0
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe', offset=12, size=4, value=lambda v: v.num('vatfe', 12, 4) + 1)]
