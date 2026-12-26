ID = 'UDF-INV-VRS-016'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
# how: blocks 96..111 (main VDS) copied to blocks 16..31
def PREP(v):
    for i in range(16):
        v.copy('block:%d' % (96 + i), 'block:%d' % (16 + i))
EDITS = [dict(at='avdp:256', offset=20, size=4, value=16, old=96),
         dict(at='avdp:N-256', offset=20, size=4, value=16, old=96),
         dict(at='avdp:N', offset=20, size=4, value=16, old=96),
         dict(at='block:16', offset=12, size=4, value=16),
         dict(at='block:17', offset=12, size=4, value=17),
         dict(at='block:18', offset=12, size=4, value=18),
         dict(at='block:19', offset=12, size=4, value=19),
         dict(at='block:20', offset=12, size=4, value=20),
         dict(at='block:21', offset=12, size=4, value=21)]
