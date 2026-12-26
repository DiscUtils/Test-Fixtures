ID = 'UDF-INV-META-001'; ELEMENT = 1
BASE = 'UDF-META-012-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='meta:main', offset=34, size=2, value=lambda v: v.num('meta:main', 34, 2) & ~0x0007 | 0x0003)]
CONTROL = [dict(at='meta:mirror', offset=34, size=2, value=lambda v: v.num('meta:mirror', 34, 2) & ~0x0007 | 0x0003)]
