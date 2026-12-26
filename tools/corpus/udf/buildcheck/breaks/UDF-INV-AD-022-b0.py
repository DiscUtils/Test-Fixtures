ID = 'UDF-INV-AD-022'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ad:/a:36', offset=0, size=4, value=lambda v: 0xC0000000 | 2 * v.bs, old=0xC0000200)]
SUBJECT = '/a'
