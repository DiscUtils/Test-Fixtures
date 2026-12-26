ID = 'UDF-INV-SPACE-036'; ELEMENT = 0
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='sbd', offset=25, size=1, value=lambda v: v.num('sbd', 25, 1) | 0x04)]
WRITE = [['create', '/n1'], ['write', '/n2', 0, 3000]]
NOTE = 'R = 10 is the record\'s choice for the root file entry; the builder is to check it against the FSD (fe:/)'
