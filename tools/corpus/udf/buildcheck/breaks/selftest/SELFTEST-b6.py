ID = 'SELFTEST'; ELEMENT = 6
# the write crashes the guest: the result is oops, and the other elements go on in a new boot
EXPECT = 'unclear'; HEARD = 'oops: '; SLOW = True
RECORD = {'break': [None] * 6 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'reserved', 'offset': 511, 'size': 1, 'value': '0x01'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'write', 'action': 'not-detected'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=511, size=1, value=1, old=0)]
WRITE = [['sysrq', 'c']]
