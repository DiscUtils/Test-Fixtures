ID = 'UDF-INV-AD-016'; ELEMENT = 1
BASE = 'UDF-AD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=34, size=2, value=lambda v: v.num('fe:/', 34, 2) & ~7 | 2)]
SUBJECT = '/'
