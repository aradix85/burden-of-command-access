"""The layer in the game itself, as a player starts it from Steam. start\\socks.py calls `begin` while the game is
still loading: from there on all is logged, and once the module is there that sets the game up the layer joins in
before and after it.
"""
import importlib.util
import os
import sys
import traceback

import log
import sentences
import speech

SETS_UP = 'hex_game.boc'  # its class BOC has the first and the last thing the game does, setup and teardown


_begun = False


def begin():
    """Only in the game: the tools and the workbench load the same engine from another program. And once: whatever
    library looks for the missing module after this brings us here again."""
    import _winapi
    global _begun
    if _begun or os.path.basename(_winapi.GetModuleFileName(0)).lower() != 'boc.exe':
        return
    _begun = True
    sys.dont_write_bytecode = True  # a player who removes the mod keeps nothing of it in the game's folder
    tried(arrive)


def arrive():
    try:
        sys.stdout = sys.stderr = log.open_in(log.FOLDER)
        log.take_in(sys.stdout)
    except OSError:  # a second game has it open, or it cannot be written: then she plays without a log
        pass
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'version.txt'), encoding='utf-8') as file:
        print('Burden of Command Access', file.read().strip())
    speech.say(sentences.TEXTS['starting'])  # a sighted player sees the game loading, for most of a minute
    sys.meta_path.insert(0, Watch(SETS_UP, join))


class Watch:
    """A finder that finds nothing itself: when that module is loaded, `then` gets it right after."""

    def __init__(self, name, then):
        self.name, self.then = name, then

    def find_spec(self, name, path=None, target=None):
        if name != self.name:
            return None
        sys.meta_path.remove(self)
        spec = importlib.util.find_spec(name)
        spec.loader = Loader(spec.loader, self.then)
        return spec


class Loader:
    """The game's own loader, and after it `then`."""

    def __init__(self, loader, then):
        self.loader, self.then = loader, then

    def __getattr__(self, name):
        return getattr(self.loader, name)

    def exec_module(self, module):
        self.loader.exec_module(module)
        tried(self.then, module)


def join(boc):
    """Around the game's own setup and teardown. A fault of the layer there is said, and the game goes on without."""
    import silence
    silence.sentry(boc)
    setup, teardown = boc.BOC.setup, boc.BOC.teardown

    def enter():
        import layer
        layer.enter()
        if importlib.util.find_spec('workbench'):  # not in what a player downloads: with it a session can look along
            import workbench
            workbench.look_along()

    def leave():
        import layer
        layer.leave()

    def with_layer():
        setup()
        tried(enter)

    def without_layer():
        try:
            leave()
        except Exception:  # not said, she is leaving; what is still kept of hers goes back at the next start
            traceback.print_exc()
        teardown()
    boc.BOC.setup, boc.BOC.teardown = map(staticmethod, (with_layer, without_layer))


def tried(step, *args):
    try:
        step(*args)
    except Exception:
        traceback.print_exc()
        speech.failure(*sentences.TEXTS['layer_failed'])
