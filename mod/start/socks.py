"""Burden of Command Access starts here. This file lies in the folder of the game, beside BoC.exe.

At every start the game's library for the internet, httplib2, looks whether there is a module of this name, for a
kind of connection hardly anybody has, and goes on without it when there is none. So the game itself loads this,
from Steam too, and nothing of the game is changed. It brings in the layer, and then says that it is not what was
looked for.
"""
import os
import sys

try:
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'BurdenOfCommandAccess'))
    import plugin
    plugin.begin()
except Exception:  # not even plugin.py, which says what goes wrong after this: the game goes on
    import traceback
    traceback.print_exc()
raise ImportError('Burden of Command Access is no SOCKS client')
