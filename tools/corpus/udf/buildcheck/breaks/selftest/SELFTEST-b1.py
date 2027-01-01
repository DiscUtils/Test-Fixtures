ID = 'SELFTEST'; ELEMENT = 1
# must not be detected: a reserved byte of the file set descriptor
EXPECT = 'agree'
RECORD = {'break': [None] * 1 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'reserved', 'offset': 511, 'size': 1, 'value': '0x01'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'not-detected'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=511, size=1, value=1, old=0)]
