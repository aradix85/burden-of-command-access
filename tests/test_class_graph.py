r"""The class graph is read from bytecode, and bytecode changes with every Python.

chokepoints and text_inventory stand on find.class_statements. A wrong base there does
not fail anywhere: it shows up as a chokepoint that looks closed. So the reader is checked here
against source whose bases are known, under whatever Python runs the tests. The one that counts
is the game's:

    mod\start\start.exe tests\test_class_graph.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import find  # noqa: E402

SOURCE = '''
class Plain: pass
class One(Plain): pass
class Two(Plain, One): pass
class Dotted(pkg.mod.Base, One): pass
class Meta(Plain, metaclass=abc.ABCMeta): pass
class ConstantKeyword(Plain, One, total=False): pass
class OnlyKeyword(metaclass=Maker): pass
class Generic_(typing.Generic[T], Plain): pass
class WithSuper(One):
    def __init__(self):
        super().__init__()
def outer():
    captured = 1
    class Inner(Plain):
        def method(self):
            return captured
'''

EXPECTED = {
    'Plain': [],
    'One': ['Plain'],
    'Two': ['Plain', 'One'],
    'Dotted': ['Base', 'One'],
    'Meta': ['Plain'],
    'ConstantKeyword': ['Plain', 'One'],
    'OnlyKeyword': [],
    'Generic_': ['Generic', 'Plain'],
    'WithSuper': ['One'],
    'Inner': ['Plain'],
}


def test_bases_of_every_class_statement():
    found = {}
    for _, code in find.loop(compile(SOURCE, 'sample', 'exec')):
        found.update(find.class_statements(code))
    assert found == EXPECTED


if __name__ == '__main__':  # under the game's own Python, which has no pytest: start.exe runs this
    test_bases_of_every_class_statement()
    print('the class reader is right under Python %d.%d' % sys.version_info[:2])
