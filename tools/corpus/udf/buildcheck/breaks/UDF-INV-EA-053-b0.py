ID = 'UDF-INV-EA-053'; ELEMENT = 0
BASE = 'UDF-EA-003-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/f', offset=112, size=4, value=lambda v: v.bs, old=0),
         dict(at='fe:/f', offset=116, size=4, value=lambda v: v.free(50)[-1], old=0),
         dict(at='fe:/f', offset=120, size=2, value=0, old=0, same_ok='partition 0 is already there')]
SUBJECT = '/f'
NOTE = 'Y is the 50th free block of partition 0'
