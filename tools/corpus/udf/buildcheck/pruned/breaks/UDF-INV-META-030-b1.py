ID = 'UDF-INV-META-030'; ELEMENT = 1
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='meta:main', offset=56, size=8, value=lambda v: v.num('meta:main', 56, 8) + v.bs, old=65536)]
