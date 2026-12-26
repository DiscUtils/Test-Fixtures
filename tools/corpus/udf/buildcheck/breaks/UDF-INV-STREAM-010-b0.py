ID = 'UDF-INV-STREAM-010'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:$sys+216', offset=108, size=68, value=lambda v: v.get('fe:$sys+216')[40:108]),
         dict(at='fe:$sys', offset=212, size=4, value=176, old=108),
         dict(at='fe:$sys', offset=56, size=8, value=176, old=108),
         dict(at='fe:$sys', offset=64, size=8, value=176, old=108),
         dict(at='fe:$sys', offset=10, size=2, value=376, old=308),
         dict(at='fe:' + nas, offset=48, size=2, value=2, old=1)]
