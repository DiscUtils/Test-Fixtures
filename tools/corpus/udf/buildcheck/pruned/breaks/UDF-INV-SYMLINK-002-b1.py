ID = 'UDF-INV-SYMLINK-002'; ELEMENT = 1
BASE = 'UDF-FTYPE-013-r1'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/subject', offset=56, size=8, value=lambda v: v.bs + 1),
         dict(at='fe:/subject', offset=64, size=8, value=lambda v: v.bs + 1)]
SUBJECT = '/subject'
