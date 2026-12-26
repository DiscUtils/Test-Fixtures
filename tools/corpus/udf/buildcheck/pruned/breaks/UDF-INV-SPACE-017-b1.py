ID = 'UDF-INV-SPACE-017'; ELEMENT = 1
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=68, size=4, value=lambda v: v.lbn('fsd'))]
WRITE = [['create', '/n1'], ['write', '/n2', 0, 3000]]
