ID = 'UDF-INV-UNIQUE-007'; ELEMENT = 0
BASE = 'UDF-STREAM-006-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/$s', offset=200, size=8, value=7, old=0),
         dict(at='fe:/$s/*UDF Macintosh Resource Fork', offset=200, size=8, value=7, old=0,
              extra="the record's how: the named stream's entry takes the same edit as a second probe")]
