ID = 'UDF-INV-TAG-007'; ELEMENT = 2
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=10, size=2, value=0),
         dict(at='fsd', offset=8, size=2, value=lambda v: v.num('fsd', 8, 2), same_ok='kept as it is',
              extra='how: descCRC keeps its CRC; written so that it is not recomputed')]
