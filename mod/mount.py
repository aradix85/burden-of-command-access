r"""Mount the BoC engine out of BoC.exe so that hex_game.* imports like any other package.

    mod\start\start.exe mod\launch.py

Runs under the Python the game bundles, started by start.exe: boot.py has by then put a finder on
sys.meta_path that serves every module BoC.exe holds. This prepares the rest of the process.
No fallbacks - whatever goes wrong breaks hard, at the point of failure.
"""
import importlib
import os
import pkgutil
import sys
import types

import boot
import silence
from game import GAME


def path_to_package(p):
    """Translate a fake __path__ back into the package name the PYZ uses."""
    p = os.path.abspath(p)
    if not p.lower().startswith(GAME.lower() + os.sep):
        return None
    return os.path.relpath(p, GAME).replace(os.sep, '.')


def patch_pkgutil(finder):
    """iter_modules only looks on disk; this is how moviepy.audio.fx.all counts its effects."""
    original = pkgutil.iter_modules

    def iter_modules(path=None, prefix=''):
        seen = set()
        for info in original(path, prefix):
            seen.add(info.name)
            yield info
        for p in path or ():
            parent = path_to_package(p)
            if parent is None:
                continue
            for child, is_package in finder.children(parent):
                if prefix + child not in seen:
                    seen.add(prefix + child)
                    yield pkgutil.ModuleInfo(finder, prefix + child, is_package)

    pkgutil.iter_modules = iter_modules


def patch_ctypes():
    """A frozen app resolves a missing library path to its basename in the bundle folder.

    Without this, sound.FMOD_Sys.load_fmod_dlls loads nothing: it asks for the FMOD libraries
    under 'hex_game\\lib', a folder that does not exist, while the .dll files sit in the game
    folder itself. Expect more of this kind; anything that looks itself up on disk falls over.
    """
    import ctypes

    def resolving(original):
        class Library(original):
            def __init__(self, name, *args, **kwargs):
                if name and not os.path.isfile(name):
                    in_game = os.path.join(GAME, os.path.basename(name))
                    if os.path.isfile(in_game):
                        name = in_game
                super().__init__(name, *args, **kwargs)

        Library.__name__ = original.__name__
        Library.__qualname__ = original.__qualname__
        return Library

    for attr in ('CDLL', 'PyDLL', 'WinDLL', 'OleDLL'):
        setattr(ctypes, attr, resolving(getattr(ctypes, attr)))


def mount():
    """Prepare the process and return the finder plus the code object of pl_main, the entry
    script that sits loose in the exe's outer archive."""
    patch_pkgutil(boot.finder)
    patch_ctypes()  # before the first game import: sound.py does `from ctypes import WinDLL`
    sys.path.append(os.path.join(GAME, 'win32'))  # pywin32 keeps its .pyd files apart
    sys.path.append(os.path.join(GAME, 'Pythonwin'))
    os.add_dll_directory(GAME)
    os.add_dll_directory(os.path.join(GAME, 'pywin32_system32'))
    os.chdir(GAME)  # conf.HG() reads hex_game\config\boc.ini relative to here
    silence.sentry(importlib.import_module('hex_game.boc'))  # before anything can call BOC.setup
    return boot.finder, boot.archive.loose_code('pl_main')


def load_pl_main(code):
    """Run the entry script under a different module name so its __main__ block stays put.

    That block is BOC.setup(), main(), BOC.teardown() and BOC.exit_process(). We call the first three
    ourselves, with our patches in between. Running it does install the game's crash hook, which on an
    uncaught error opens a window and tries to upload a report to the developer; while
    building we put the default hook back.
    """
    module = types.ModuleType('boc_pl_main')
    module.__file__ = os.path.join(GAME, 'hex_game', 'pl_main.py')
    sys.modules['boc_pl_main'] = module
    try:
        exec(code, module.__dict__)
    finally:
        sys.excepthook = sys.__excepthook__
    return module
