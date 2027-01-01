ID = 'SELFTEST'; ELEMENT = 5
# must be reported: the base does not hold what the record says
EXPECT = 'bad-edit'
RECORD = {'break': [None] * 5 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': '0x0105'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'refuses'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=0, size=2, value=0x0105, old=257)]
