ID = 'UDF-INV-SPACE-008'; ELEMENT = 0
BASE = 'UDF-SPACE-016-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='use', offset=52, size=4, value=lambda v: v.num('use', 44), old=200)]
WRITE = [['write', '/new', 0, 20000]]
