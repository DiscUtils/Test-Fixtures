ID = 'SELFTEST'; ELEMENT = 3
# must be reported: the edit changes nothing
EXPECT = 'bad-edit'
RECORD = {'break': [None] * 3 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': '0x0100'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'refuses'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=0, size=2, value=0x0100)]
