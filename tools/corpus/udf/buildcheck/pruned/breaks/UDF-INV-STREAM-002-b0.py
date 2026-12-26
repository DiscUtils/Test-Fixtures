ID = 'UDF-INV-STREAM-002'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
def last_free(v):      # the record's choice: highest block of partition 0 that the bitmap marks free and that is all zero
    b = v.get('sbd')
    for n in range(v.num('sbd', 16) - 1, -1, -1):
        if b[24 + n // 8] >> n % 8 & 1 and not any(v.get('lb:0:%d' % n)):
            return n
    raise ValueError('no free blank block')
EDITS = [dict(at='fid:$sys/*UDF Non-Allocatable Space', offset=24, size=4, value=last_free)]
