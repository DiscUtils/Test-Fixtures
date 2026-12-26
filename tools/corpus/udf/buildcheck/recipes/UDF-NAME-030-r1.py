CASE = 'UDF-NAME-030'; ROUTE = 1
WRITER = ('udftools@1.3',)
# block count 4096 chosen
HOST = '''
truncate -s 8M img.img
$MKUDFFS --utf8 --vid=café img.img 4096
'''
CHECKS = [
    ('pvd', 24, 5, b'\x08caf\xe9'),
    ('pvd', 55, 1, 5),
]
