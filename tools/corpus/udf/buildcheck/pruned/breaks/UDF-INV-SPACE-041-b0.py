ID = 'UDF-INV-SPACE-041'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid+84', offset=0, size=4, value=lambda v: v.num('pd', 192, 4) + 1, old=lambda v: v.num('pd', 192, 4))]
