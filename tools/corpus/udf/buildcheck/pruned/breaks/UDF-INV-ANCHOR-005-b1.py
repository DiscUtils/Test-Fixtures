ID = 'UDF-INV-ANCHOR-005'; ELEMENT = 1
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=0, size=2, value=3, old=2)]
CONTROL = [dict(at='avdp:' + n, offset=4, size=1, value=lambda v, n=n: v.num('avdp:' + n, 4, 1) + 1 & 0xFF) for n in ('N-256', 'N')]
