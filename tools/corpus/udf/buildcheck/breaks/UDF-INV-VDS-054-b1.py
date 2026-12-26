ID = 'UDF-INV-VDS-054'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='lvd', offset=436, size=4, value=lambda v: v.num('pvd', 12, 4))]
WRITE = [['create', '/new']]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
