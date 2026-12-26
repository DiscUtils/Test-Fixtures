ID = 'UDF-INV-STREAM-023'; ELEMENT = 0
BASE = 'UDF-EFE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=152, size=4, value=lambda v: v.bs),
         dict(at='fe:/', offset=156, size=6, value=0xFFFFFF00)]
