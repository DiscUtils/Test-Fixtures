ID = 'UDF-INV-FID-024'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/file1', offset=20, size=4, value=0),
         dict(at='fid:/file1', offset=24, size=4, value=0),
         dict(at='fid:/file1', offset=28, size=2, value=0, same_ok='the record writes 0; the base has one partition, so the reference is 0 already')]
SUBJECT = '/file1'
