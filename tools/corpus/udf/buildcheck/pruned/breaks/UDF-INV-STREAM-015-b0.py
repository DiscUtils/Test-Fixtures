ID = 'UDF-INV-STREAM-015'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=212, size=4, value=8, old=0),
         dict(at='fe:' + nas, offset=10, size=2, value=208, old=200),
         dict(at='fe:' + nas + '+216', offset=0, size=4, value=lambda v: 0x40000000 | v.bs),
         dict(at='fe:' + nas + '+216', offset=4, size=4, value=lambda v: v.free(1)[0])]
WRITE = [['create', '/new'], ['write', '/new', 0, 65536]]
