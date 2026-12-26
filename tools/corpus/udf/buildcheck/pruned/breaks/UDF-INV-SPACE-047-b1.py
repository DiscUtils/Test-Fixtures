ID = 'UDF-INV-SPACE-047'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:$sys/*UDF Non-Allocatable Space', offset=212, size=4, value=8, old=0),
         dict(at='fe:$sys/*UDF Non-Allocatable Space', offset=10, size=2, value=208),
         dict(at='fe:$sys/*UDF Non-Allocatable Space+216', offset=0, size=4, value=lambda v: v.bs),
         dict(at='fe:$sys/*UDF Non-Allocatable Space+216', offset=4, size=4, value=lambda v: v.free(1)[0])]
NOTE = 'Y is the first block the space bitmap marks free (the record leaves the choice to the builder)'
