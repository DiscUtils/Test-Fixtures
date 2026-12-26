ID = 'UDF-INV-ANCHOR-002'; ELEMENT = 2
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=8, size=2, value=lambda v: v.num('avdp:256', 8, 2) + 1 & 0xFFFF)]
CONTROL = [dict(at='avdp:' + n, offset=4, size=1, value=lambda v, n=n: v.num('avdp:' + n, 4, 1) + 1 & 0xFF) for n in ('N-256', 'N')]
