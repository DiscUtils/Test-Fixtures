ID = 'UDF-INV-ANCHOR-013'; ELEMENT = 1
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=16, size=4, value=0, old=8192),
         dict(at='avdp:N-256', offset=16, size=4, value=0, old=8192),
         dict(at='avdp:N', offset=16, size=4, value=0, old=8192)]
# the other copy: the reserve extent of every anchor
CONTROL = [dict(at='avdp:256', offset=24, size=4, value=0, old=8192),
           dict(at='avdp:N-256', offset=24, size=4, value=0, old=8192),
           dict(at='avdp:N', offset=24, size=4, value=0, old=8192)]
