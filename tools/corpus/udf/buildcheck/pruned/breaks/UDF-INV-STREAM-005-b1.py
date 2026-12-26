ID = 'UDF-INV-STREAM-005'; ELEMENT = 1
BASE = 'UDF-STREAM-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/$s', offset=152, size=4, value=lambda v: v.bs, old=0),
         dict(at='fe:/$s', offset=156, size=4, value=lambda v: v.num('fe:/$s', 12), old=0),
         dict(at='fe:/$s', offset=160, size=2, value=0, same_ok='the base field is zero already')]
