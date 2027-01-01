ID = 'UDF-GRD-EA-025'
BASE = 'UDF-BASE-005-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=12, size=4, value=lambda v: v.num('ea:/f+24', 8, 4) - 16, old=0)]
SUBJECT = '/f'
