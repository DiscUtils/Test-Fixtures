ID = 'UDF-CHK-EA-027'
BASE = 'UDF-BASE-007-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+72', offset=0, size=2, value=lambda v: v.num('ea:/f+72', 0, 2) + 1, old=0x05C7)]
SUBJECT = '/f'
