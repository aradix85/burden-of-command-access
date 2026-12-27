r"""Check the chokepoints: does one wrapper still cover every screen, dialog and key map?

    mod\start\start.exe tools\chokepoints.py

The layer does not hook features, it hooks a handful of root methods. That only works while no
subclass overrides such a method without calling super: one that does would silently drop out of
the layer, and playing would never prove the absence. The class graph can.

Everything is read from the live build: which classes exist, what their bases are, which of them
define the method, and whether that definition mentions super. A class added by an update is
therefore seen the first time this runs. Mentioning super is not proof that it is reached: a call
behind a condition passes this check, and for the key handler that is exactly what happens - see
EVERY_DEFINITION.

Run it after every game update, next to tools\hooks.py.
"""
import sys

import find

# root class, method, what a wrapper on it buys us
CHOKEPOINTS = [
    ('ModalInterface', '__init__', 'every dialog, on open'),
    ('ModalInterface', 'update_txt', 'the text of every dialog'),
    ('ModalInterface', 'update_title', 'the title of every dialog'),
    ('Interface', '__init__', 'every screen'),
    ('GameEngineListener', 'notify', 'every event, for every listener'),
    ('DialogBox', 'gen_and_prep_ChoicesColI', 'the choices of every dialog'),
    ('ModalInterface', 'die', 'the closing of every dialog'),
    ('TextBox', 'update_image', 'every other picture in a dialog'),
    ('TextBox', 'update_caption', 'every other caption in a dialog'),
    ('GameCommand', 'choose_choice', 'every choice made in the story'),
    ('MessageSprite', '__init__', 'every message: barks, rolls, refusals, changes to a unit,'
                                  ' whose round it is'),
    ('CombatConditionsCol', '__init__', 'the combat conditions of every shot'),
]

# Where one wrapper is known not to be enough, so the layer wraps every definition. Measured in the
# running game on 1.1.37: a real key in a story dialog reaches ChoiceModalControllerMap.process_key
# and never ControllerMap.process_key, although the override mentions super. This lists the
# definitions, so that one an update adds is seen.
EVERY_DEFINITION = [
    ('ControllerMap', 'process_key', 'every keystroke, in every context'),
]

# Not a chokepoint: UnitSpecialActionButton.gen_txt. Text that is asked for is not text that passes
# by, so there is nothing to intercept - the layer calls it on each button. Four commands override
# it without super, which is exactly right for a method that returns the command's own name.


def descendants(bases, root):
    seen, edge = set(), {root}
    while edge:
        found = {c for c, bs in bases.items() if c not in seen and c != root and bs & edge}
        seen |= found
        edge = found
    return seen


def live_methods():
    """(class, method) -> code object, for every method defined in the live build."""
    data, places = find.modules()
    out = {}
    for module in sorted(places):
        for path, sub in find.loop(find.codeobject(data, places[module])):
            parts = path.split('.')
            if len(parts) == 3:  # <module>.Class.method
                out[(parts[1], parts[2])] = sub
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    bases = find.class_graph()
    live = live_methods()
    print('%d classes in the live build\n' % len(bases))

    leaks = 0
    for root, method, buys in CHOKEPOINTS:
        kids = descendants(bases, root)
        overrides, escapes = [], []
        for cls in sorted(kids):
            code = live.get((cls, method))
            if code is None:
                continue
            overrides.append(cls)
            # Zero-argument super() still loads the name, so co_names carries it.
            if 'super' not in code.co_names:
                escapes.append(cls)
        print('%s.%s  — %s' % (root, method, buys))
        print('  %d subclasses, %d override it' % (len(kids), len(overrides)))
        if escapes:
            leaks += len(escapes)
            print('  ESCAPES THE HOOK (no super): %s' % ', '.join(escapes))
        else:
            print('  no escapes: one wrapper covers all of them')
        print()

    for root, method, buys in EVERY_DEFINITION:
        own = [root] + [cls for cls in sorted(descendants(bases, root)) if (cls, method) in live]
        print('%s.%s  — %s' % (root, method, buys))
        print('  wrap all %d definitions: %s\n' % (len(own), ', '.join(own)))

    print('total escapes: %d' % leaks)
    return 1 if leaks else 0


if __name__ == '__main__':
    sys.exit(main())
