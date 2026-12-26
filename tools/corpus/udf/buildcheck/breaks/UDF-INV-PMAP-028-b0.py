ID = 'UDF-INV-PMAP-028'; ELEMENT = 0
BASE = 'UDF-META-012-r0'; CHECKSUM = 'recompute'
name = b'*UDF Bogus Partition' + bytes(3)
EDITS = [dict(at='pmap:1', offset=5, size=23, value=name, old=b'*UDF Metadata Partition'),
         dict(at='rpmap:1', offset=5, size=23, value=name, old=b'*UDF Metadata Partition')]
