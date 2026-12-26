ID = 'UDF-INV-SPACE-015'; ELEMENT = 0
BASE = 'UDF-SPACE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=64, size=4, value=23),
         dict(at='rpd', offset=64, size=4, value=23),
         dict(at='lvid', offset=80, size=4, value=0xFFFFFFFF)]
WRITE = [['write', '/new', 0, 3000]]
