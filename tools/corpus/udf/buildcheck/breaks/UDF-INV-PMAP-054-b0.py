ID = 'UDF-INV-PMAP-054'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
# the design also cuts the image to 3800 blocks, which is not an edit of bytes
EDITS = [dict(at='ad:/cut:1', offset=4, size=4, value=3543)]
SUBJECT = '/cut'
