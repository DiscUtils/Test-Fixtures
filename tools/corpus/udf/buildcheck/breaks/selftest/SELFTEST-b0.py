ID = 'SELFTEST'; ELEMENT = 0
# must be refused: no file set descriptor is left
EXPECT = 'agree'
RECORD = {'break': [None] * 0 + [{'edits': [{'structure': 'fileSetDesc', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': '0x0105'}],
                                   'checksum': 'recompute', 'also_breaks': []}],
          'expected': {'reader': [{'path': 'mount', 'action': 'refuses'}]}}
BASE = 'UDF-VAL-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=0, size=2, value=0x0105, old=256)]
HEARD = 'kernel: UDF-fs: '      # the kernel's messages must arrive
