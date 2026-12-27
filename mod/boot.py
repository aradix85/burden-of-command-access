r"""The first stage: let the Python the game bundles find everything BoC.exe carries.

    mod\start\start.exe <script> [arguments]      start.exe runs this file, which runs the script

The game folder holds python3NN.dll, a base_library.zip with the least Python needs to come up,
and the binary modules. Everything else is bytecode inside BoC.exe: the rest of the standard
library and all of the game in the PYZ, and a few bootstrap modules, struct among them, loose
beside it. The game's own bootstrap puts a finder for all of that on sys.meta_path; this does the
same, and then runs the script it was given.

Until that finder stands, only built-in modules and base_library.zip exist: keep the imports at
the top of this file to those.
"""
import marshal
import os
import sys
import zlib

from _frozen_importlib import ModuleSpec

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game

NAMESPACE_PACKAGE = 3  # PYZ_ITEM_NSPKG: a folder name only, it carries no code
PACKAGE_KINDS = (1, NAMESPACE_PACKAGE)  # PYZ_ITEM_PKG is the package with an __init__
OUTER_END = b'MEI\014\013\012\013\016'  # the cookie that closes the outer archive
MODULE, SCRIPT = 'm', 's'


class Archive:
    """BoC.exe as PyInstaller built it: an outer archive of loose items, and in it the PYZ."""

    def __init__(self, path):
        with open(path, 'rb') as f:
            self.data = f.read()
        self.base = self.data.find(b'PYZ\x00')
        self.toc = dict(marshal.loads(self.data[self.base + self.number(self.base + 8):]))
        self.loose = dict(self.loose_items())

    def number(self, at):
        return int.from_bytes(self.data[at:at + 4], 'big')

    def code(self, name):
        """The code object of a module in the PYZ."""
        _, off, length = self.toc[name]
        return marshal.loads(zlib.decompress(self.data[self.base + off:self.base + off + length]))

    def loose_items(self):
        """(name, (kind, where, length, compressed)) of every loose item: the bootstrap modules
        and the scripts the exe runs, pl_main last."""
        cookie = self.data.rfind(OUTER_END)
        start = len(self.data) - self.number(cookie + 8)
        at = start + self.number(cookie + 12)
        end = at + self.number(cookie + 16)
        while at < end:
            length = self.number(at)
            name = self.data[at + 18:at + length].rstrip(b'\0').decode()
            yield name, (chr(self.data[at + 17]), start + self.number(at + 4), self.number(at + 8),
                         self.data[at + 16])
            at += length

    def loose_code(self, name):
        _, where, length, compressed = self.loose[name]
        raw = self.data[where:where + length]
        return marshal.loads(zlib.decompress(raw) if compressed else raw)


class Finder:
    """Resolves every name BoC.exe holds, as the game's own importer does."""

    def __init__(self, archive):
        # Not named `archive`: win32com takes a loader with that attribute for a zip importer.
        self.exe = archive
        self.toc = archive.toc
        self.modules = {name for name, item in archive.loose.items() if item[0] == MODULE}

    def find_spec(self, name, path=None, target=None):
        if name in self.modules:
            is_package = False
        elif name in self.toc:
            is_package = self.toc[name][0] in PACKAGE_KINDS
        else:
            return None
        origin = self.fake_path(name, is_package)
        spec = ModuleSpec(name, self, origin=origin, is_package=is_package)
        spec.has_location = True
        if is_package:
            spec.submodule_search_locations = [os.path.dirname(origin)]
        return spec

    def fake_path(self, name, is_package):
        """Game code derives paths with inspect.getfile, so these must point into the game folder."""
        parts = name.split('.')
        if is_package:
            return os.path.join(game.GAME, *parts, '__init__.py')
        return os.path.join(game.GAME, *parts) + '.py'

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__name__
        if name in self.modules:
            exec(self.exe.loose_code(name), module.__dict__)
        elif self.toc[name][0] != NAMESPACE_PACKAGE:
            exec(self.exe.code(name), module.__dict__)

    def get_resource_reader(self, name):
        """Code comes from the PYZ; data files simply sit in the game folder."""
        import importlib.readers
        import types
        return importlib.readers.FileReader(types.SimpleNamespace(path=self.fake_path(name, True)))

    def children(self, parent):
        """Direct submodules of a package, as the PYZ holds them."""
        prefix = parent + '.'
        for name, item in self.toc.items():
            rest = name[len(prefix):]
            if name.startswith(prefix) and rest and '.' not in rest:
                yield rest, item[0] in PACKAGE_KINDS


game.require_game_python()  # the bytecode in the exe is of that version and no other
archive = Archive(game.EXE)
finder = Finder(archive)
sys.meta_path.insert(0, finder)

if __name__ == '__main__':
    import runpy

    sys.modules['boot'] = sys.modules['__main__']  # `import boot` finds this, not a second one
    sys.argv = sys.argv[1:]
    sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[0])))
    runpy.run_path(sys.argv[0], run_name='__main__')
