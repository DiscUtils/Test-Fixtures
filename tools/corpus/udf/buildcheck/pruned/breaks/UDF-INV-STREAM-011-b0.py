ID = 'UDF-INV-STREAM-011'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:$sys/', offset=24, size=4, value=lambda v: v.lbn('fe:/'), old=lambda v: v.num('fsd', 468))]
