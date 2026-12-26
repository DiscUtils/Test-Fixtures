ID = 'UDF-INV-STREAM-001'; ELEMENT = 0
BASE = 'UDF-STREAM-014-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=152, size=4, value=lambda v: v.bs),
         dict(at='fe:/', offset=156, size=4, value=lambda v: v.num('lvd', 252))]
