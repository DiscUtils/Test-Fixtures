ID = 'UDF-INV-ANCHOR-007'; ELEMENT = 0
BASE = 'UDF-ANCHOR-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='avdp:256', offset=16, size=4, value=0, old=8192),
         dict(at='avdp:N-256', offset=16, size=4, value=0, old=8192),
         dict(at='avdp:N', offset=16, size=4, value=0, old=8192)]
# the redundant copy is the reserve sequence of the same anchor
CONTROL = [dict(at='avdp:256', offset=28, size=4, value=0)]
