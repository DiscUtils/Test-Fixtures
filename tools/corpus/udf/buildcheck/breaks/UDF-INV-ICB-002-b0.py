ID = 'UDF-INV-ICB-002'; ELEMENT = 0
BASE = 'UDF-ICB-002-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='next:/', offset=40, size=4, value=lambda v: v.lbn('fe:/')),
         dict(at='next:/', offset=44, size=2, value=0, old=0, same_ok='the record writes partition reference 0; the base holds it')]
