ID = 'UDF-GRD-EA-026'
BASE = 'UDF-BASE-006-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=12, size=4, value=lambda v: v.num('ea:/f+24', 12, 4) + 12, old=12)]
SUBJECT = '/f'
