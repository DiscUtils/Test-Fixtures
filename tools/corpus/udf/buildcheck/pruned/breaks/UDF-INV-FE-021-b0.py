ID = 'UDF-INV-FE-021'; ELEMENT = 0
BASE = 'UDF-EA-021-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=74, size=2, value=lambda v: v.num('ea:/f', 46, 2) - 1)]
SUBJECT = '/f'
SAYS = ['/f:atime']
NOTE = 'the file of the base of UDF-EA-021 is /f'
