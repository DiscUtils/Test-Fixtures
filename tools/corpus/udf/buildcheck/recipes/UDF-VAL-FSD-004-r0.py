CASE = 'UDF-VAL-FSD-004'; ROUTE = 0
WRITER = ('udftools@1.3',)
HOST = '''
$MKUDFFS --lvid= --vid= --fsid= --fullvsid= img.img 4096
'''
def empty(n):
    return b'\x08' + bytes(n - 2) + b'\x01'
CHECKS = [
    ('pvd', 24, 32, empty(32)),                    # volIdent
    ('pvd', 72, 128, empty(128)),                  # volSetIdent
    ('lvd', 84, 128, empty(128)),                  # logicalVolIdent
    ('vds:4', 116, 128, empty(128)),               # IUVD logical volume identifier
    ('fsd', 112, 128, empty(128)),                 # FSD logicalVolIdent
    ('fsd', 304, 32, empty(32)),                   # fileSetIdent
]
