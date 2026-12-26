ID = 'UDF-INV-ANCHOR-001'; ELEMENT = 1
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:N', offset=20, size=4, value=lambda v: v.num('avdp:256', 20, 4) + 16)]
