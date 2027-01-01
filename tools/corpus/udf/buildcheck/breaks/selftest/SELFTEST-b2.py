ID = 'SELFTEST'; ELEMENT = 2
# a false record: the harness must say so
EXPECT = 'differs'
RECORD = {'break': [None] * 2 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': '0x0105'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'not-detected'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=0, size=2, value=0x0105, old=256)]
