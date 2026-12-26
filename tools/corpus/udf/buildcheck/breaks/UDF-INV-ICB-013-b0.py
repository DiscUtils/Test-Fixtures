ID = 'UDF-INV-ICB-013'; ELEMENT = 0
BASE = 'UDF-FE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/f1', offset=24, size=4, value=lambda v: v.num('pd', 192, 4))]
SUBJECT = '/f1'
