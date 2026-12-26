ID = 'UDF-INV-STREAM-026'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
def twice(v):                  # the record's `how`: a copy of the 68-byte child FID right after it, in the ICB
    end = 216 + v.num('fe:$sys', 208, 4) + v.num('fe:$sys', 212, 4)
    v.put('fe:$sys', end, v.get('fid:$sys/*UDF Non-Allocatable Space'))
PREP = twice
EDITS = [dict(at='fe:$sys', offset=56, size=8, value=lambda v: v.num('fe:$sys', 56, 8) + 68, old=108),
         dict(at='fe:$sys', offset=64, size=8, value=lambda v: v.num('fe:$sys', 64, 8) + 68),
         dict(at='fe:$sys', offset=212, size=4, value=lambda v: v.num('fe:$sys', 212, 4) + 68, old=108),
         dict(at='fe:$sys', offset=10, size=2, value=lambda v: v.num('fe:$sys', 10, 2) + 68)]
