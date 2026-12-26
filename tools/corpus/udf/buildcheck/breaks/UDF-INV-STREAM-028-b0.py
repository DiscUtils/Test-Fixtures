ID = 'UDF-INV-STREAM-028'; ELEMENT = 0
BASE = 'UDF-EFE-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fe:/', offset=156, size=6, value=lambda v: int.from_bytes(v.get('fsd')[468:472], 'little'))]
