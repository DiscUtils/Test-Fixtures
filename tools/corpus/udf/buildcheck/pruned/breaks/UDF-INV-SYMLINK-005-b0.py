ID = 'UDF-INV-SYMLINK-005'; ELEMENT = 0
BASE = 'UDF-SYMLINK-001-r0'; CHECKSUM = 'recompute'
IMAGE = 'ext'
EDITS = [dict(at='ad:/link:0', offset=0, size=4, value=lambda v: v.num('ad:/link:0', 0) & 0x3FFFFFFF | 0x80000000)]
SUBJECT = '/link'
