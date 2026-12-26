ID = 'UDF-INV-VAT-027'; ELEMENT = 0
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=144, size=2, value=lambda v: v.num('vat', 146, 2) + 1)]
