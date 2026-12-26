ID = 'UDF-INV-FID-035'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/dir1/', offset=24, size=4, value=lambda v: v.num('fid:/dir1', 24, 4))]
SUBJECT = '/dir1'
WRITE = [['mkdir', '/new'], ['rename', '/dir1', '/new/dir1']]
