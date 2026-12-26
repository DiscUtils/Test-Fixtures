ID = 'UDF-INV-DIRECTORY-017'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=28, size=2, value=1, old=3),
         dict(at='fsd', offset=30, size=2, value=1, old=3),
         dict(at='fid:/file1+38', offset=1, size=5, value=b'a.b.c', old=b'file1')]
SAYS = ['/file1:(node)', '/a.b.c:(node)']
