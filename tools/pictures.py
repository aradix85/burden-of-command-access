r"""Which kinds of picture an update of the game added: each can show a sighted player something without a word.

    mod\start\start.exe tools\pictures.py             what is new and what is gone; status 1 when anything is new
    ... tools\pictures.py --accept                    make this build the new comparison

Everything the game draws is a class under GameSprite. On 27 December 2026 all those that had a picture of their own
were gone through against what the layer says; reports\haken.md, `Pictures without a word`, has the outcome. So only
what comes after has to be looked at: read it with tools\find.py and ask what it tells a sighted player.
"""
import json
import os
import sys

import find
from chokepoints import descendants

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'reports', 'pictures_baseline.json')


def main():
    now = sorted(descendants(find.class_graph(), 'GameSprite'))
    if '--accept' in sys.argv:
        with open(BASELINE, 'w', encoding='utf-8', newline='\n') as file:
            json.dump(now, file, indent=0)
        print('recorded', len(now), 'kinds of picture')
        return 0
    with open(BASELINE, encoding='utf-8') as file:
        before = json.load(file)
    new, gone = sorted(set(now) - set(before)), sorted(set(before) - set(now))
    print(len(now), 'kinds of picture,', len(new), 'new,', len(gone), 'gone')
    for name in new:
        print('  new ', name)
    for name in gone:
        print('  gone', name)
    return 1 if new else 0


if __name__ == '__main__':
    sys.exit(main())
