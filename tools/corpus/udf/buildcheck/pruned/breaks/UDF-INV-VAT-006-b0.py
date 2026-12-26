ID = 'UDF-INV-VAT-006'; ELEMENT = 0
BASE = 'UDF-VAT-033-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:1', offset=38, size=2, value=lambda v: v.num('pmap:1', 38, 2) + 1, old=0)]
