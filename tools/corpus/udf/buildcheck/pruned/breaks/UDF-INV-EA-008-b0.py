ID = 'UDF-INV-EA-008'; ELEMENT = 0
BASE = 'UDF-EA-012-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='eahd:/dev0', offset=4, size=1, value=lambda v: v.num('eahd:/dev0', 4, 1) ^ 1)]
SUBJECT = '/dev0'
