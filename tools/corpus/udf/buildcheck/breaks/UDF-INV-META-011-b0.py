ID = 'UDF-INV-META-011'; ELEMENT = 0
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='meta:main', offset=12, size=4, value=lambda v: v.num('pmap:1', 40) + 1, old=lambda v: v.num('pmap:1', 40))]
CONTROL = [dict(at='meta:mirror', offset=12, size=4, value=lambda v: v.num('pmap:1', 44) + 1, old=lambda v: v.num('pmap:1', 44))]
