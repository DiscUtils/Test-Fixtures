ID = 'UDF-INV-EA-043'; ELEMENT = 0
BASE = 'UDF-VAT-030-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe+196', offset=0, size=44, value=lambda v: v.get('vatfe')[396:440]),
         dict(at='vatfe', offset=168, size=4, value=20, old=220),
         dict(at='vatfe', offset=10, size=2, value=224, old=424)]
