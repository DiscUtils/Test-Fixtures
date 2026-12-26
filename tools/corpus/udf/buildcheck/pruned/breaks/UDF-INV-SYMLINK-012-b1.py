ID = 'UDF-INV-SYMLINK-012'; ELEMENT = 1
BASE = 'UDF-FTYPE-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/subject', offset=56, size=8, value=lambda v: v.num('fe:/subject', 56, 8) - 1, old=11)]
SUBJECT = '/subject'
