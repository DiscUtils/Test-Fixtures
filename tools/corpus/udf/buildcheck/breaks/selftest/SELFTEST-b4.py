ID = 'SELFTEST'; ELEMENT = 4
# must be reported: the edit hits another structure than the record names
EXPECT = 'bad-edit'
RECORD = {'break': [None] * 4 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': '0x0105'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'refuses'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=0, size=2, value=0x0105)]
