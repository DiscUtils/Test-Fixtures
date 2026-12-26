ID = 'UDF-INV-EA-031'; ELEMENT = 0
BASE = 'UDF-EA-055-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='ea:$vat+24', offset=12, size=4, value=149, old=146),
         dict(at='ea:$vat+72', offset=0, size=2, value=lambda v: sum(v.get('ea:$vat+24')[:48]) - 146 + 149 & 0xFFFF)]
