ID = 'UDF-INV-EA-042'; ELEMENT = 0
BASE = 'UDF-VAT-030-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe+200', offset=12, size=4, value=145, old=146),
         dict(at='vatfe+248', offset=0, size=2, value=lambda v: v.num('vatfe+248', 0, 2) - 1)]
