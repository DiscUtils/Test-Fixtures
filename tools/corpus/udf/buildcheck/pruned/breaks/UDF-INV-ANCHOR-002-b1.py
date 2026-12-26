ID = 'UDF-INV-ANCHOR-002'; ELEMENT = 1
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='avdp:256', offset=4, size=1, value=lambda v: v.num('avdp:256', 4, 1) + 1 & 0xFF)]
CONTROL = [dict(at='avdp:' + n, offset=4, size=1, value=lambda v, n=n: v.num('avdp:' + n, 4, 1) + 1 & 0xFF) for n in ('N-256', 'N')]
