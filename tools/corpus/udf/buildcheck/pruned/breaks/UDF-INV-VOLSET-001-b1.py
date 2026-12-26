ID = 'UDF-INV-VOLSET-001'; ELEMENT = 1
BASE = 'fresh image'; CHECKSUM = 'recompute'
# fresh image: mkudffs --blocksize=2048, every other option default; the 8 MiB size is a choice
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
EDITS = [dict(at='pvd', offset=488, size=2, value=lambda v: v.num('pvd', 488, 2) & ~0x0001)]
