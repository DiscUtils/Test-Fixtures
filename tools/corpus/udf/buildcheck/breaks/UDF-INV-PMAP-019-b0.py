ID = 'UDF-INV-PMAP-019'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=64, size=4, value=0),
         dict(at='pd', offset=56, size=4, value=512, old=0),
         dict(at='pd', offset=60, size=4, value=0x00FFFFFF)]
ENTRIES = {0: dict(mode='any')}     # depends_on names a condition the base has (not forced read-only), not one mount
# BOTH copies: the rule is about the content, so the reserve sequence's copy gets the same edits
EDITS += [dict(e, at='r' + e['at']) for e in EDITS if e['at'].split(':')[0].split('+')[0] in ('pvd', 'lvd', 'pd', 'pmap', 'vds')]
