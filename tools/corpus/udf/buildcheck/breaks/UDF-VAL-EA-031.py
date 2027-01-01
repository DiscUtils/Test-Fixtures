ID = 'UDF-VAL-EA-031'
BASE = 'UDF-VAL-VAT-008-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe+248', offset=2, size=8, value=lambda v: v.num('vatfe', 160, 8) + 1)]
