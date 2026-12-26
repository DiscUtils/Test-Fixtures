ID = 'UDF-INV-STREAM-018'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fid:' + nas, offset=19, size=1, value=12, old=27),
         dict(at='fid:' + nas + '+38', offset=0, size=14, value=b'\x08*UDF Backup\x00\x00'),
         dict(at='fid:' + nas, offset=10, size=2, value=36, old=52),
         dict(at='fe:$sys', offset=56, size=8, value=92, old=108),
         dict(at='fe:$sys', offset=64, size=8, value=92, old=108),
         dict(at='fe:$sys', offset=212, size=4, value=92, old=108),
         dict(at='fe:$sys', offset=10, size=2, value=292, old=308)]
