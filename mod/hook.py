"""How the layer hangs on a method of the game that puts text on the screen. No game needed.

The game's method runs unchanged and its result goes back unchanged; afterwards, or before it, the
layer does its own part, mostly saying what the method just showed. What the layer does there runs
inside the game's process, on the game's own objects, so a fault in it must not take the game down:
it goes to stderr and into `faults`, which a session reads through the bridge, and the game goes on.
"""
import os
import traceback

faults = []  # (class, method, what went wrong), for a session that asks through the bridge
_HERE = os.path.dirname(os.path.abspath(__file__))


def ours(trouble):
    """Whether what went wrong did so in a line of the layer's own, not in the game's code it called."""
    where = traceback.extract_tb(trouble.__traceback__)[-1].filename
    return os.path.dirname(os.path.abspath(where)) == _HERE


def _guarded(cls, name, tell, *args, **kwargs):
    try:
        tell(*args, **kwargs)
    except Exception as trouble:
        fault = cls.__name__, name, '%s: %s' % (type(trouble).__name__, trouble)
        if fault not in faults:  # some hooks run once per frame
            traceback.print_exc()
            faults.append(fault)


def after(cls, name, tell):
    """Wrap the method cls defines itself under that name: tell(self, result, *args, **kwargs)
    runs once the game's own method has returned."""
    inner = vars(cls)[name]

    def wrapper(self, *args, **kwargs):
        result = inner(self, *args, **kwargs)
        _guarded(cls, name, tell, self, result, *args, **kwargs)
        return result

    wrapper.__name__ = name
    setattr(cls, name, wrapper)


def before(cls, name, tell):
    """The same, but tell(self, *args, **kwargs) runs first: for what the layer must finish before
    the game goes on."""
    inner = vars(cls)[name]

    def wrapper(self, *args, **kwargs):
        _guarded(cls, name, tell, self, *args, **kwargs)
        return inner(self, *args, **kwargs)

    wrapper.__name__ = name
    setattr(cls, name, wrapper)
