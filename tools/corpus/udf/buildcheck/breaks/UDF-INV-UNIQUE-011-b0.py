ID = 'UDF-INV-UNIQUE-011'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/file2', offset=200, size=8, value=lambda v: v.num('fe:/file1', 200, 8))]
SUBJECT = '/file2'
