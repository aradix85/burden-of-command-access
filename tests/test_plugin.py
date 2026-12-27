"""How the layer joins the game that Steam starts: once, after the module that sets the game up, around its first and
last step, and without ever keeping the game from starting. That the game loads start/socks.py by itself is
measured with BoC.exe; see reports/launcher.md."""
import os
import runpy
import sys
import types

import pytest

MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod')
sys.path.insert(0, MOD)
import plugin  # noqa: E402
import speech  # noqa: E402


@pytest.fixture(autouse=True)
def heard(monkeypatch):
    """A recorder in place of NVDA in every test here, and the layer as a player has it, without the workbench."""
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    monkeypatch.setattr(plugin.importlib.util, 'find_spec', lambda name: None)
    return recorder.spoken


def test_the_layer_gets_the_module_right_after_the_game_has_loaded_it_and_once(tmp_path, monkeypatch):
    monkeypatch.undo()
    (tmp_path / 'sets_up.py').write_text('ready = True\n')
    monkeypatch.syspath_prepend(str(tmp_path))
    got = []
    watch = plugin.Watch('sets_up', lambda module: got.append((module.__name__, module.ready)))
    monkeypatch.setattr(sys, 'meta_path', [watch, *sys.meta_path])
    import sets_up
    assert got == [('sets_up', True)] and watch not in sys.meta_path and sets_up.ready
    del sys.modules['sets_up']


def game(order):
    class BOC:
        setup, teardown = staticmethod(lambda: order.append('setup')), staticmethod(lambda: order.append('teardown'))
    return types.SimpleNamespace(BOC=BOC, init_sentry_sdk='the real one')


def test_the_layer_enters_after_the_setup_and_leaves_before_the_teardown(heard, monkeypatch):
    order = []
    monkeypatch.setitem(sys.modules, 'layer', types.SimpleNamespace(
        enter=lambda: order.append('enter'), leave=lambda: order.append('leave')))
    boc = game(order)
    plugin.join(boc)
    boc.BOC.setup()
    boc.BOC.teardown()
    assert order == ['setup', 'enter', 'leave', 'teardown'] and boc.init_sentry_sdk() is None and heard == []


def test_the_workbench_looks_along_only_where_it_lies_beside_the_layer(monkeypatch):
    order = []
    monkeypatch.setitem(sys.modules, 'layer', types.SimpleNamespace(enter=lambda: order.append('enter')))
    monkeypatch.setitem(sys.modules, 'workbench', types.SimpleNamespace(look_along=lambda: order.append('looks along')))
    for there in (True, None):
        monkeypatch.setattr(plugin.importlib.util, 'find_spec', lambda name, there=there: there)
        boc = game(order)
        plugin.join(boc)
        boc.BOC.setup()
    assert order == ['setup', 'enter', 'looks along', 'setup', 'enter']


def test_a_fault_of_the_layer_is_said_and_the_game_goes_on(heard, monkeypatch, capsys):
    order = []
    monkeypatch.setitem(sys.modules, 'layer', types.SimpleNamespace(enter=lambda: order[5]))
    boc = game(order)
    plugin.join(boc)
    boc.BOC.setup()
    assert order == ['setup'] and heard and heard[0].startswith('Burden of Command Access')


def test_a_fault_while_she_leaves_is_not_said_and_the_game_still_closes(heard, monkeypatch, capsys):
    order = []
    monkeypatch.setitem(sys.modules, 'layer', types.SimpleNamespace(leave=lambda: order[5]))
    boc = game(order)
    plugin.join(boc)
    boc.BOC.teardown()
    assert order == ['teardown'] and heard == [] and 'IndexError' in capsys.readouterr().err


def test_without_a_log_the_layer_joins_all_the_same(heard, monkeypatch):
    """A second game that is started holds the log of the first."""
    def held(folder):
        raise PermissionError(folder)
    monkeypatch.setattr(plugin.log, 'open_in', held)
    monkeypatch.setattr(sys, 'meta_path', [*sys.meta_path])
    plugin.arrive()
    assert len(heard) == 1 and isinstance(sys.meta_path[0], plugin.Watch)


def test_a_crash_is_said_and_gives_her_settings_back_and_ends_the_game(heard, monkeypatch, capsys):
    import layer
    order = []
    monkeypatch.setattr(layer, 'give_back', lambda: order.append('hers back'))
    monkeypatch.setattr(layer.os, '_exit', order.append)
    layer.crashed(KeyError, KeyError('a unit'), None)
    assert len(heard) == 1 and order == ['hers back', 1] and "KeyError: 'a unit'" in capsys.readouterr().err


def test_the_door_says_that_it_is_not_what_was_looked_for_whatever_happens(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, 'plugin', types.SimpleNamespace(begin=lambda: 1 / 0))
    monkeypatch.setattr(sys, 'path', [*sys.path])
    with pytest.raises(ImportError):
        runpy.run_path(os.path.join(MOD, 'start', 'socks.py'))
    assert 'ZeroDivisionError' in capsys.readouterr().err


def test_outside_the_game_nothing_begins(heard):
    plugin.begin()
    assert heard == [] and not any(isinstance(finder, plugin.Watch) for finder in sys.meta_path)
