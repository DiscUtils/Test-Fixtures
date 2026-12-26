ID = 'UDF-INV-EA-034'; ELEMENT = 0
BASE = 'UDF-EA-018-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=12, size=4, value=lambda v: v.num('ea:/f+24', 8, 4) - 16, old=0)]
SUBJECT = '/f'
