ID = 'UDF-INV-STREAM-004'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=152, size=4, value=lambda v: v.num('fsd', 464), old=0),
         dict(at='fe:' + nas, offset=156, size=4, value=lambda v: v.num('fsd', 468), old=0),
         dict(at='fe:' + nas, offset=160, size=2, value=0, same_ok='the base field is zero already')]
