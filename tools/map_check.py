r"""Does the map agree with the running game? Ask the engine and compare.

    py -3.12 tools\map_check.py tutorial_1      that scenario
    py -3.12 tools\map_check.py all             every scenario; over two hours

It starts the game itself, opens the scenario fresh and stops the game again, one game per
scenario: the map says how a scenario begins, and the first story dialog already moves units.

Four comparisons, each against what the engine itself says:
  hexes       the z and the class of every hex
  distance    Map.calc_hex_dist for pairs spread over the map, against hexes.distance
  direction   Map.calc_angle_between_HexIs for the same pairs, against hexes.bearing
  units       class and turn of entry of every unit, and which class stands on which hex now

Exit status 1 if anything differs. Runs under any Python.
"""
import collections
import itertools
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE, 'mod'))  # behind tools\: bridge here is the client, not the game side
import bridge
import drive
import hexes
import map as world_map

MAP = drive.MODEL + '.get_MapI()'


def check(scen):
    """Print the four comparisons for the scenario open in the game; returns how much differs."""
    width, height = scen['map']['width'], scen['map']['height']
    wrong = 0

    heights, classes = [], []
    for row in range(height):
        live = drive.ask('(lambda M: [(type(M.get_HexI(x, %d)).__name__, M.get_HexI(x, %d).z) '
                         'for x in range(%d)])(%s)' % (row, row, width, MAP))
        for column, (cls, z) in enumerate(live):
            spot = scen['map']['hexes']['%d,%d' % (column, row)]
            if z != spot['height']:
                heights.append(((column, row), z, spot['height']))
            if not cls.endswith(spot['class']):  # the engine puts the region's name in front
                classes.append(((column, row), cls, spot['class']))
    print('height: %d hexes, %d differ %s' % (width * height, len(heights), heights[:3]))
    print('hex class: %d differ %s' % (len(classes), classes[:3]))
    wrong += len(heights) + len(classes)

    spread = {(0, 0), (1, 0), (0, 1), (1, 1), (width - 1, 0), (width - 2, height - 1), (0, height - 1),
              (width // 2, height // 2), (width // 2 + 1, height // 2), (5, 3), (6, 3), (7, 2)}
    spread = sorted(p for p in spread if p[0] < width and p[1] < height)  # a small map has fewer
    pairs = list(itertools.permutations(spread, 2))
    live = drive.ask('(lambda M: [(M.calc_hex_dist(M.get_HexI(*a), M.get_HexI(*b)), '
                     'round(M.calc_angle_between_HexIs(M.get_HexI(*a), M.get_HexI(*b)), 3)) '
                     'for a, b in %r])(%s)' % (pairs, MAP))
    far = [(pair, d) for pair, (d, _) in zip(pairs, live, strict=True) if d != hexes.distance(*pair)]
    # the engine's angle runs clockwise from east, a bearing clockwise from north
    off = [(pair, a) for pair, (_, a) in zip(pairs, live, strict=True)
           if abs((a + 90 - hexes.bearing(*pair) + 180) % 360 - 180) > 0.01]
    print('distance: %d pairs, %d differ %s' % (len(pairs), len(far), far[:3]))
    print('direction: %d pairs, %d differ %s' % (len(pairs), len(off), off[:3]))
    wrong += len(far) + len(off)

    turn, live = drive.ask('(lambda M: (M.get_curr_game_turn_n(), [(type(u).__name__, '
                           '(u.get_HexI().map_x, u.get_HexI().map_y) if u.get_HexI() else None, u.turn_of_entry) '
                           'for p in M.get_PlayerIs() for u in p.UnitIs]))(%s)' % drive.MODEL)
    # A unit that starts destroyed is a wreck and no unit of a player, unless it is to be wrecked in
    # a later turn: until then the game holds it as a unit, on its hex from the start.
    ours = [(u['name'], u.get('map_xy'), u.get('turn_of_entry') or 0, u.get('start_destroyed_f'))
            for side in scen['players'] for u in side['units']
            if not u.get('start_destroyed_f') or u.get('turn_of_entry')]
    # Several units can share a class, so both comparisons count what there is, not one per class.
    # A unit that enters in a later turn has its hex in the scenario but is not on the map yet.
    arriving = collections.Counter((cls, entry) for cls, _, entry in live)
    planned = collections.Counter((name, entry) for name, _, entry, _ in ours)
    entries = sorted(((arriving - planned) + (planned - arriving)).elements())
    there = collections.Counter((cls, tuple(spot)) for cls, spot, _ in live if spot is not None)
    due = collections.Counter((name, tuple(spot)) for name, spot, entry, wreck in ours
                              if spot and (entry <= turn or wreck))
    places = sorted(((there - due) + (due - there)).elements())
    print('units: %d in the game and %d in the map, %d differ in class or turn of entry %s'
          % (len(live), len(ours), len(entries), entries[:3]))
    print('units on the map in turn %d: %d in the game and %d due by the map, %d differ in hex %s'
          % (turn, sum(there.values()), sum(due.values()), len(places), places[:3]))
    return wrong + len(entries) + len(places)


def main(wanted):
    """Each scenario in a game of its own, one after another: a second scenario does not start in
    a game that already runs one."""
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    names = world_map.nicknames()
    differing = []
    for campaign, name, path in world_map.scenarios():
        if wanted not in ('all', name):
            continue
        try:
            scen = world_map.world(campaign, name, path, names)
        except FileNotFoundError:  # a developer's test scenario without its map
            continue
        print('== %s/%s' % (campaign, name), flush=True)
        drive.start('%s/%s.scen' % (campaign, name), past_dialogs=False)
        if check(scen):
            differing.append(name)
        print('   the game is %s' % bridge.quit_game(), flush=True)
    print('== %d scenarios differ: %s' % (len(differing), ', '.join(differing)))
    return 1 if differing else 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
