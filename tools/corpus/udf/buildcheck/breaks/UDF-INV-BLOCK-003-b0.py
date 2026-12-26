ID = 'UDF-INV-BLOCK-003'; ELEMENT = 0
BASE = 'UDF-SPACE-002-r0'; CHECKSUM = 'recompute'
# the first short_ad starts at byte 40 of the unallocated space entry
EDITS = [dict(at='use+40', offset=0, size=4, value=0x7FFFFFFF)]
