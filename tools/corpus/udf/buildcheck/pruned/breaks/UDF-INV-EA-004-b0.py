ID = 'UDF-INV-EA-004'; ELEMENT = 0
BASE = 'UDF-EA-003-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=168, size=4, value=lambda v: v.bs + 4),
         dict(at='fe:/f', offset=10, size=2, value=lambda v: v.bs - 16, extra='the record\'s how: descCRCLength = block size - 16')]
SUBJECT = '/f'
