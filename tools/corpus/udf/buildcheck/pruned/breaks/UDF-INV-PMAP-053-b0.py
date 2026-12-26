ID = 'UDF-INV-PMAP-053'; ELEMENT = 0
BASE = 'UDF-PMAP-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='pd', offset=72, size=4, value=512, old=0),
         dict(at='pd', offset=76, size=4, value=0, old=0, same_ok='mkudffs writes the extent as zero'),
         dict(at='rpd', offset=72, size=4, value=512, old=0, extra='how: repeat on the reserve sequence copy'),
         dict(at='rpd', offset=76, size=4, value=0, old=0, same_ok='mkudffs writes the extent as zero', extra='how: repeat on the reserve sequence copy')]
