ID = 'UDF-INV-VDS-072'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vds:7:0+24', offset=0, size=4, value=lambda v: v.bs + 1)]
NOTE = 'numAllocDescs >= 1 on the base is assumed by the record'
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
