ID = 'UDF-GRD-VAT-019'
BASE = 'UDF-VAL-VAT-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=0, size=2, value=lambda v: v.num('vatfe', 56, 8) + 1, old=152)]
