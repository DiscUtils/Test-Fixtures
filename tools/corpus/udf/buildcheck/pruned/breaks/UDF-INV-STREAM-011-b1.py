ID = 'UDF-INV-STREAM-011'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:$sys', offset=48, size=2, value=lambda v: v.num('fe:$sys', 48, 2) + 1)]
