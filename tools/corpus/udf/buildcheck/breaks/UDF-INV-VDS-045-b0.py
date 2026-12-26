ID = 'UDF-INV-VDS-045'; ELEMENT = 0
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=216, size=1, value=1, old=0)]
WRITE = [['create', '/new']]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
