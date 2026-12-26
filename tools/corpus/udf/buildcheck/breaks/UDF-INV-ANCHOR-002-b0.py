ID = 'UDF-INV-ANCHOR-002'; ELEMENT = 0
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=12, size=4, value=257, old=256)]
CONTROL = [dict(at='avdp:' + n, offset=4, size=1, value=lambda v, n=n: v.num('avdp:' + n, 4, 1) + 1 & 0xFF) for n in ('N-256', 'N')]
