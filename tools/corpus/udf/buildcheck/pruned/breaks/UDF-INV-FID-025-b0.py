ID = 'UDF-INV-FID-025'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/file1', offset=24, size=4, value=lambda v: v.num('lvd', 252, 4))]
SUBJECT = '/file1'
