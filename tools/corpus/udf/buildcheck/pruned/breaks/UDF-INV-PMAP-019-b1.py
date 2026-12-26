ID = 'UDF-INV-PMAP-019'; ELEMENT = 1
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=188, size=4, value=0),
         dict(at='pd', offset=192, size=4, value=0xFFFFFFFF)]
ENTRIES = {0: dict(mode='any')}     # depends_on names a condition the base has (not forced read-only), not one mount
