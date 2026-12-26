ID = 'UDF-INV-EA-032'; ELEMENT = 0
BASE = 'UDF-EA-060-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:/f+24', offset=12, size=4, value=lambda v: v.num('ea:/f+24', 8, 4) - 47, old=4)]
SUBJECT = '/f'
