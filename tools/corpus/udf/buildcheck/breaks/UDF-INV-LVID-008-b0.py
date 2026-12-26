ID = 'UDF-INV-LVID-008'; ELEMENT = 0
BASE = 'UDF-LVID-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvid', offset=96, size=46, value=lambda v: v.get('lvid')[88:134]),
         dict(at='lvid', offset=72, size=4, value=2, old=1),
         dict(at='lvid', offset=84, size=4, value=lambda v: v.num('lvid', 80, 4)),
         dict(at='lvid', offset=88, size=4, value=lambda v: v.num('lvid', 84, 4)),
         dict(at='lvid', offset=92, size=4, value=lambda v: v.num('lvid', 84, 4)),
         dict(at='lvid', offset=10, size=2, value=lambda v: v.num('lvid', 10, 2) + 8)]
