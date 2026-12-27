r"""Where the game is and which Python it runs: the one place for both, and neither is written down.

The game bundles its own interpreter as python3NN.dll in its folder, and an update can replace
it. start\start.exe finds the game through Steam and runs our code under that interpreter; here
the same two facts are read back for whoever needs them.
"""
import os
import re
import sys

STARTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'start', 'start.exe')


def where():
    """The game folder. Under the game's own Python that is where the interpreter itself lives;
    a tool under any other Python asks the starter, which asks Steam."""
    import _winapi
    folder = os.path.dirname(_winapi.GetModuleFileName(sys.dllhandle))
    if os.path.isfile(os.path.join(folder, 'BoC.exe')):
        return folder
    import subprocess
    return subprocess.run([STARTER, '--where'], capture_output=True, check=True).stdout.decode('utf-8')


GAME = where()
EXE = os.path.join(GAME, 'BoC.exe')


def python_version():
    """The Python the game bundles, as 'major.minor', from the name of its interpreter DLL."""
    (minor,) = re.findall(r'^python3(\d+)\.dll$', '\n'.join(os.listdir(GAME)), re.M | re.I)
    return '3.' + minor


def require_game_python():
    """Stop unless this interpreter is the version the game bundles."""
    wants, this = python_version(), '%d.%d' % sys.version_info[:2]
    if this != wants:
        sys.exit('the game runs Python %s and this is %s: start it with mod\\start\\start.exe'
                 % (wants, this))
