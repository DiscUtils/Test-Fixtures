ID = 'UDF-INV-FID-020'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/file1', offset=18, size=1, value=0x02, old=0),
         dict(at='fid:/file1', offset=24, size=4, value=lambda v: v.num('fsd', 404, 4)),
         dict(at='fid:/file1', offset=28, size=2, value=lambda v: v.num('fsd', 408, 2), same_ok="one partition: the root's reference number is the one the FID has")]
SUBJECT = '/file1'
