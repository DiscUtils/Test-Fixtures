ID = 'UDF-INV-FID-001'; ELEMENT = 0
BASE = 'UDF-FID-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/ab', offset=36, size=2, value=2, old=0),
         dict(at='fid:/ab+38', offset=0, size=2, value=bytes(2), old=b'\x08a'),
         dict(at='fid:/ab+40', offset=0, size=4, value=b'\x08ab\x00')]
SUBJECT = '/ab'
