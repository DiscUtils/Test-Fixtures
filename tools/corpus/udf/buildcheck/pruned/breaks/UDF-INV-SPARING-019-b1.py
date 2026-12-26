ID = 'UDF-INV-SPARING-019'; ELEMENT = 1
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pmap:0', offset=52, size=4, value=lambda v: v.at('pd') // v.bs)]
