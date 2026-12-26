ID = 'UDF-INV-VAT-022'; ELEMENT = 0
BASE = 'UDF-VAT-007-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ads:$vat', offset=4, size=4, value=lambda v: v.nblocks)]
