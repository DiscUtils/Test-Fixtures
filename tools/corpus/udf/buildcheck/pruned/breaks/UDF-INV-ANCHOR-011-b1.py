ID = 'UDF-INV-ANCHOR-011'; ELEMENT = 1
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=28, size=4, value=lambda v: v.num('avdp:256', 20, 4) + 8),
         dict(at='avdp:N-256', offset=28, size=4, value=lambda v: v.num('avdp:N-256', 20, 4) + 8),
         dict(at='avdp:N', offset=28, size=4, value=lambda v: v.num('avdp:N', 20, 4) + 8)]
