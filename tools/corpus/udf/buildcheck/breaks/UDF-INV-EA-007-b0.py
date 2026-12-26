ID = 'UDF-INV-EA-007'; ELEMENT = 0
BASE = 'UDF-EA-012-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='eahd:/dev0', offset=12, size=4, value=lambda v: v.lbn('fe:/dev0') + 1, old=lambda v: v.lbn('fe:/dev0'))]
SUBJECT = '/dev0'
