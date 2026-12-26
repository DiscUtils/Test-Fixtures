ID = 'UDF-INV-VDS-001'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vds:8', offset=0, size=2, value=3, old=8),
         dict(at='vds:8', offset=10, size=2, value=496,
              same_ok='the terminating descriptor of the base already states CRC length 496'),
         dict(at='vds:8', offset=20, size=4, value=lambda v: v.num('avdp', 16, 4)),
         dict(at='vds:8', offset=24, size=4, value=lambda v: v.num('avdp', 20, 4))]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
