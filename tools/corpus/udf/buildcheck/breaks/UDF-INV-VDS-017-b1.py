ID = 'UDF-INV-VDS-017'; ELEMENT = 1
BASE = 'UDF-VDS-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pvd', offset=55, size=1, value=0xFF)]
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
