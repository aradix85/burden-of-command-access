r"""Inventory every place in the engine that produces text for the player, and say what covers it.

    mod\start\start.exe tools\text_inventory.py
    ... tools\text_inventory.py --list     one line per producing class

The layer is only complete if nothing the game writes on screen goes unspoken. This walks every
code object in the live build, collects every method whose name belongs to a text-producing family,
and resolves the defining class to a root in the class graph. What one root covers, one wrapper
covers; anything that resolves to no root needs a hook of its own.

Names and inheritance both come from the live build, so a class an update added is resolved like
any other. Story event modules that the game loads from disk next to its .ink files are not in the
PYZ and are not counted here.
"""
import collections
import re
import sys

import find

# Text a sighted player reads comes out of one of these. Split by what the mod does with them.
ON_DEMAND = [          # ask the object, when the player wants to know
    'gen_txt', 'gen_val_txt', 'gen_label_txt', 'gen_mouse_over_txt', 'gen_disabled_txt',
    'get_fail_txt', 'get_pass_txt', 'gen_txts_and_actions_lss', 'gen_title_txt',
]
PUSHED = [             # arrives on its own, and has to be caught as it passes
    'update_txt', 'update_title', 'update_title_txt', 'update_history_txt', 'update_caption',
]
FAMILY = re.compile('^(%s)$' % '|'.join(ON_DEMAND + PUSHED))

# root class -> what a single wrapper on it is worth
ROOTS = [
    ('ModalInterface', 'every dialog'),
    ('UnitAttrChangeSprite', 'every change to a unit'),
    ('MessageSprite', 'every message drawn on the map or in the HUD'),
    ('FontSprite', 'every string that becomes pixels'),
    ('GameSprite', 'other sprites'),
    ('View', 'a whole screen area'),
    ('Interface', 'a screen'),
    ('GT_Object', 'model side: ask it, it does not draw'),
]


def ancestors(bases, cls, seen=None):
    seen = seen if seen is not None else set()
    for base in bases.get(cls, ()):
        if base not in seen:
            seen.add(base)
            ancestors(bases, base, seen)
    return seen


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    show = '--list' in sys.argv
    bases = find.class_graph()
    data, places = find.modules()

    per_method = collections.Counter()
    producers = {}                      # class -> [module, {methods}]
    for module in sorted(places):
        for path, _ in find.loop(find.codeobject(data, places[module])):
            parts = path.split('.')
            if len(parts) != 3 or not FAMILY.match(parts[2]):
                continue
            per_method[parts[2]] += 1
            producers.setdefault(parts[1], [module, set()])[1].add(parts[2])

    print('%d classes produce text, %d definitions in total\n'
          % (len(producers), sum(per_method.values())))
    for name, count in per_method.most_common():
        kind = 'on demand' if name in ON_DEMAND else 'pushed'
        print('  %-26s %4d   %s' % (name, count, kind))

    print('\n--- which root covers each producer ---')
    by_root = collections.defaultdict(list)
    orphans = []
    for cls, (module, methods) in sorted(producers.items()):
        family = ancestors(bases, cls) | {cls}
        root = next((r for r, _ in ROOTS if r in family), None)
        (by_root[root] if root else orphans).append((cls, module, methods))
    for root, worth in ROOTS:
        if by_root[root]:
            print('  %-22s %4d classes — %s' % (root, len(by_root[root]), worth))
    print('  %-22s %4d classes — NEEDS ITS OWN HOOK' % ('no root', len(orphans)))
    for cls, module, _ in orphans:
        print('      %-38s %s' % (cls, module))

    if show:
        print('\n--- every producing class ---')
        for root, _ in ROOTS:
            for cls, module, methods in by_root[root]:
                print('  %-14s %-34s %-24s %s'
                      % (root, cls, module, ','.join(sorted(methods))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
