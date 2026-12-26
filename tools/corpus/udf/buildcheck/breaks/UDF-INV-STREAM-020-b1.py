ID = 'UDF-INV-STREAM-020'; ELEMENT = 1
BASE = 'UDF-FID-025-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:$sys/', offset=8, size=2, value=lambda v: v.num('fid:$sys/', 8, 2) ^ 0xFFFF)]
