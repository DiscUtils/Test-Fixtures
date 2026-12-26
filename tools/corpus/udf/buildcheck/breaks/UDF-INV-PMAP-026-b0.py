ID = 'UDF-INV-PMAP-026'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=188, size=4, value=lambda v: v.num('avdp', 20)),
         dict(at='rpd', offset=188, size=4, value=lambda v: v.num('avdp', 20))]
