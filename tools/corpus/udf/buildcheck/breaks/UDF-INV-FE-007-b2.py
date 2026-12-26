ID = 'UDF-INV-FE-007'; ELEMENT = 2
BASE = 'UDF-EA-003-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=168, size=4, value=lambda v: v.bs - 176 - 8 + 1, old=24),
         dict(at='fe:/f', offset=10, size=2, value=lambda v: v.bs - 16, extra='the record\'s how: descCRCLength is capped at block size - 16')]
SUBJECT = '/f'
