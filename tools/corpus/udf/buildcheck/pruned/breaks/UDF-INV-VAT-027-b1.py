ID = 'UDF-INV-VAT-027'; ELEMENT = 1
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=146, size=2, value=lambda v: v.num('vat', 148, 2) + 1)]
