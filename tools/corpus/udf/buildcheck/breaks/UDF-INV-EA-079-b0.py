ID = 'UDF-INV-EA-079'; ELEMENT = 0
BASE = 'UDF-VAT-030-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe+248', offset=2, size=8, value=lambda v: v.num('vatfe', 160, 8) + 1)]
