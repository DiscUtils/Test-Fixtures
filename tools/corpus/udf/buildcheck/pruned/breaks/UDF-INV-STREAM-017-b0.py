ID = 'UDF-INV-STREAM-017'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fid:' + nas, offset=19, size=1, value=21, old=27),
         dict(at='fid:' + nas, offset=10, size=2, value=44, old=52),
         dict(at='fid:' + nas + '+38', offset=0, size=21, value=b'\x08*UDF Power Cal Table'),
         dict(at='fid:' + nas + '+38', offset=21, size=1, value=0),
         dict(at='fe:$sys', offset=56, size=8, value=100, old=108),
         dict(at='fe:$sys', offset=64, size=8, value=100, old=108),
         dict(at='fe:$sys', offset=212, size=4, value=100, old=108),
         dict(at='fe:$sys', offset=10, size=2, value=300, old=308),
         dict(at='fe:' + nas, offset=34, size=2, value=lambda v: v.num('fe:' + nas, 34, 2) & ~7 | 3),
         dict(at='fe:' + nas, offset=56, size=8, value=37),
         dict(at='fe:' + nas, offset=64, size=8, value=37),
         dict(at='fe:' + nas, offset=10, size=2, value=237, old=200),
         dict(at='fe:' + nas, offset=212, size=4, value=37),
         dict(at='fe:' + nas + '+216', offset=0, size=37, value=bytes(36) + b'\x20')]
