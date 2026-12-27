"""The layer's own keys: handled before the game sees them, in every screen and dialog.

The game hands each key to process_key of the key map that is active. Several classes define that
method themselves and do not all reach the root, so every definition is wrapped; they are looked up
in the living class tree, not listed here. A key of the layer acts on pressing and never reaches
the game; every other key goes through unchanged. A release goes where its press went, so the game
never sees half a key. The definitions call each other through super, but only with keys the
outermost one let through, so a key acts once.

keys.json names the keys, by pygame's key name, and the command each gives: those that work
anywhere, those of a list the player is reading, those of an open dialog or screen, and those of the
battlefield. A key can be named with shift; one that is not works with shift as well. While a list
is open every key is the layer's, so that nothing she presses while reading moves the game on. A
dialog and a screen are lists too, see dialogs.py and screens.py: beside a dialog every other key
stays the game's, on a screen none does; and on the battlefield, see battlefield.py, the keys that give
an order do. texts.json says how a command is spoken of.

With NVDA in sleep mode for the game its own Ctrl does not stop speech there: the layer's
does. The game loses nothing by it: it reads Ctrl as a modifier from the keyboard's state, not from
the key, and some of its dialogs close on any key they see.
"""
import itertools
import json
import os
import sys
import traceback

import battlefield
import dialogs
import films
import hook
import manual
import screens
import sentences
import speech
from reading import NOT_OURS, Reading

KEYS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'keys.json')
with open(KEYS, encoding='utf-8') as _file:
    NAMED = json.load(_file)
_left = None     # what opens the list again of which a line is being chosen
wrapped = []     # the classes install() found, for a session that asks through the bridge
reading = None   # the list the player is reading, or None
read_at = None   # the key map that list was opened at: it is open only while keys arrive there
chosen = None    # what Enter does on a line of that list, given its number, or None
back = None      # what Escape opens instead of closing it: the list this one came from, or None
is_text = False  # whether it is a text to read
told = None      # what arrow right does on a line, given its number, or None
arrived_at = None  # the key map of the last key of a screen: where a list it asked for opens
taken = set()    # keys whose press the layer took: their release is the layer's too
pressing = 0     # the number of the key she pressed, while what it does is being done, or else 0
_presses = itertools.count(1)


def definitions(root):
    """Every class under root, root included, whose own body defines process_key."""
    found, waiting = [], [root]
    while waiting:
        cls = waiting.pop(0)
        waiting.extend(cls.__subclasses__())
        if 'process_key' in vars(cls) and cls not in found:
            found.append(cls)
    return found


def open_list(lines, key_map, choose=None, at=0, came_from=None, tell=None, text=False):
    """Start reading a list at the top. Arrows walk it, Escape closes it; see keys.json. With choose,
    Enter closes it and hands over the number of the line; what that gives back is the game's part. at is
    the line it starts at, came_from opens the list Escape goes back to, tell says more about a line.
    In a text to read, unlike a list of the battlefield, no key of the battlefield works: space would end the round.

    The list belongs to the key map the key arrived at. When the game opens or closes a dialog or
    changes screen, keys arrive at another map: the list is then gone without a word, and the key
    is the game's again. An empty list opens nothing and stays silent.
    """
    global reading, read_at, chosen, back, told, is_text
    if lines:
        reading, read_at, chosen, back, told, is_text = Reading(lines), key_map, choose, came_from, tell, text
        reading.at = min(at, len(lines) - 1)  # it can have become shorter meanwhile
        speech.say(reading.line(), speech.REPLACE)


def _read(line):
    if line is not None:  # past an end there is nothing to say
        speech.say(line, speech.REPLACE)


def _close(key_map, event):
    global reading
    reading = None
    if back:
        return back()
    return speech.say(sentences.TEXTS['list_closed'], speech.REPLACE)


def again():
    """What opens the list that is open now once more, at the line she is on; None without one."""
    if reading is None:
        return None
    lines, at, was = reading.lines, reading.at, (chosen, back, told, is_text)
    return lambda: open_list(lines, read_at, was[0], at, *was[1:])


def reopen():
    """What opens the list again of which a line has just been chosen, at that line, or None."""
    return _left


def _pick(key_map, event):
    global reading, _left
    if chosen:
        number, _left = reading.at, again()
        reading = None
        try:
            return chosen(number)
        finally:
            _left = None
    return None


def _tell(key_map, event):
    if told:
        told(reading.at)


LIST_ACTS = {'next': lambda key_map, event: _read(reading.step(1)),
             'previous': lambda key_map, event: _read(reading.step(-1)),
             'first': lambda key_map, event: _read(reading.end(last=False)),
             'last': lambda key_map, event: _read(reading.end(last=True)),
             'pick': _pick, 'tell': _tell, 'close': _close}


def walked(key_map):
    """The dialog, the screen or the battlefield that keys at this key map walk, or None."""
    return dialogs.at(key_map) or screens.at(key_map) or battlefield.at(key_map)


def _on(name):
    def act(key_map, event):
        global arrived_at
        arrived_at = key_map
        return walked(key_map).do(name, event)
    return act


def parse(name, code):
    """A key as keys.json names it, 'shift .': its code, by pygame's code(name), and whether with shift."""
    plain = name.removeprefix('shift ')
    return code(plain), name != plain


def find(bindings, key, shift):
    """The command of a key; one that is not named with shift works with shift too."""
    return bindings.get((key, shift), bindings.get((key, False), NOT_OURS))


def command(key, shift, bindings, key_map):
    """What this key gives right now: a command, None for a key the layer takes and ignores, or
    NOT_OURS. bindings: per place of keys.json, such as 'in a list', (key code, shift) -> command."""
    global reading
    if key_map is not read_at:
        reading = None
    anywhere = find(bindings['anywhere'], key, shift)
    if reading is not None:
        found = find(bindings['in a list'], key, shift)
        if found is NOT_OURS:
            found = anywhere
        if found is NOT_OURS:
            here = walked(key_map)  # the first keys of the battlefield work in its lists too
            found = find(bindings[here.keys], key, shift) if here else NOT_OURS
            if is_text or found not in getattr(here, 'first', ()):
                return None
            reading = None  # what it does can make every line of this list old
        return found
    here = walked(key_map)
    found = find(bindings[here.keys], key, shift) if here else NOT_OURS
    if found is not NOT_OURS:
        if here.takes(found):
            return found
        if here.leaves(found):
            return NOT_OURS
    return here.others() if here and anywhere is NOT_OURS else anywhere


def _failed():
    traceback.print_exc()
    speech.failure(*sentences.TEXTS['key_failed'])


def safely(act):
    """For what the layer does itself within a part of the game's, such as a list after a click."""
    try:
        act()
    except Exception:
        _failed()


def shown(lines):
    """Whether these are the lines she has open, with nothing of the game's in front of them since."""
    interface = screens._interface()
    front = interface and (interface.get_ModalI() or interface).get_ControllerMapI()
    return bool(reading) and reading.lines is lines and front is read_at


def wrap(cls, bindings, acts, pressed, shifted, closes=lambda event: False):
    """Put the layer in front of this class's process_key.

    acts: command -> function, which gets the key map the key arrived at and the game's event for
    it. pressed is the event type for a key going down, shifted(event) says whether shift is held, closes(event)
    whether Windows closes the window with it. An act that breaks must not take the game
    down with it: it speaks as a failure. An act can hand back a part of the game's to run; what
    breaks there in the game's code is the game's own and goes where the game sends it.
    """
    inner = vars(cls)['process_key']

    def process_key(self, *args, **more):
        global pressing
        before, pressing = pressing, pressing or next(_presses)
        try:
            return handle(self, *args, **more)
        finally:
            pressing = before

    def handle(self, _type, key, *rest, **more):
        if _type != pressed:
            if key not in taken:
                return inner(self, _type, key, *rest, **more)
            taken.discard(key)
            return None
        name = games_part = shift = None
        try:
            # A key the game makes up itself, for its robots, carries no event.
            shift = rest[0] is not None and shifted(rest[0])
            name = NOT_OURS if rest[0] is not None and closes(rest[0]) else command(key, shift, bindings, self)
            if name not in (None, NOT_OURS):
                games_part = acts[name](self, rest[0])
        except Exception:
            _failed()
        if name is NOT_OURS:
            taken.discard(key)
            return inner(self, _type, key, *rest, **more)
        taken.add(key)
        print('[KEY]', key, 'shift' if shift else '', name, file=sys.stderr, flush=True)
        if games_part:
            try:
                games_part()
            except Exception as trouble:
                if not hook.ours(trouble):
                    raise
                _failed()
        return None

    cls.process_key = process_key


def install():
    import pygame
    from hex_game import controller

    def say_keys(ControllerMapI, event):
        """The keys that matter here; where that is a choice out of many, the last line gives the rest."""
        page, before = walked(ControllerMapI), again()
        first = getattr(page, 'first', None)
        if not first:
            return all_keys(ControllerMapI, page, before)
        lines = sentences.first_keys(NAMED[page.keys], first, sentences.TEXTS)
        return open_list(lines, ControllerMapI, lambda number: all_keys(ControllerMapI, page, reopen())
                         if number == len(lines) - 1 else reopen()(), came_from=before)

    def all_keys(ControllerMapI, page, before):
        """The layer's keys, and what the game's own table of this key map allows right now."""
        here = {**bindings['anywhere'], **{key: name for key, name in (bindings[page.keys] if page else {}).items()
                                           if name == 'choose' or page.takes(name)}}
        layer = [('escape', 'film')] if films.playing() else []
        layer += [(('shift ' if shift else '') + controller.gt_key_name(key), name)
                 for (key, shift), name in [*here.items(), *(  # a screen is a list itself, walked by the same keys
                     {} if page and page.keys == 'on a screen' else bindings['in a list']).items()]]
        game = [(controller.gt_key_name(key),
                 [mask for mask, flag
                  in zip(ControllerMapI.mods_order, binding[:-1], strict=True) if flag],
                 binding[-1])
                for (key, _released), binding in ControllerMapI.key_mapping_lkup.items()
                if (key, False) not in here and ControllerMapI.allow_keys_p(binding[-1])
                and (not page or page.others() is NOT_OURS)]
        open_list(sentences.keys_lines(layer, game, sentences.TEXTS), ControllerMapI, came_from=before)

    def silence(ControllerMapI, event):
        speech.silence()

    bindings = {where: {parse(name, pygame.key.key_code): act for name, act in keys.items()}
                for where, keys in NAMED.items()}
    acts = {**LIST_ACTS, **{name: _on(name) for where in ('on a screen', 'on the battlefield')
                            for name in bindings[where].values()},
            'keys': say_keys, 'silence': silence, 'buttons': screens.open_on_map, 'manual': manual.open_at,
            'type': screens.typed}
    for cls in definitions(controller.ControllerMap):
        wrap(cls, bindings, acts, pygame.KEYDOWN, lambda event: bool(event.mod & pygame.KMOD_SHIFT),
             lambda event: event.key == pygame.K_F4 and bool(event.mod & pygame.KMOD_ALT))
        wrapped.append(cls.__name__)
