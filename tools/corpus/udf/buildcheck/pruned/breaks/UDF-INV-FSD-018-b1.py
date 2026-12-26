ID = 'UDF-INV-FSD-018'; ELEMENT = 1
BASE = 'UDF-FSD-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fsd', offset=448, size=4, value=lambda v: v.bs, old=0),
         dict(at='fsd', offset=452, size=4, value=lambda v: v.num('fsd', 404, 4)),
         dict(at='fsd', offset=456, size=2, value=0, old=0, same_ok='the record writes partition reference 0; the base field is zero')]
