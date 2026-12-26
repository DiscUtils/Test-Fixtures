ID = 'UDF-INV-LVID-018'; ELEMENT = 1
BASE = 'UDF-LVID-004-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='block:130', offset=18, size=2, value=lambda v: v.num('lvid', 18, 2) - 1, old=lambda v: v.num('lvid', 18, 2))]
NOTE = "block: the copy at LVID block + 2 of recipe UDF-LVID-004-r0; no locator names it"
