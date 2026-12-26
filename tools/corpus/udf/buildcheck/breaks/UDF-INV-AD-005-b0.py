ID = 'UDF-INV-AD-005'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='aed:0:/a', offset=20, size=4, value=lambda v: v.bs - 24 + 1, old=16)]
SUBJECT = '/a'
