r"""The fixed world, read from the game files without the game: what should be there.

    py -3.12 tools\map.py build          write map\<campaign>\<scenario>.json for every scenario
    py -3.12 tools\map.py                one line per scenario
    py -3.12 tools\map.py tutorial_1     that scenario in full

A .scen file is JSON behind a comment line: a list of [key, value...] pairs that names the map,
the date, the conditions, the last turn, the victory conditions, the objectives and both players
with their units. A .tmx file is a Tiled map: one layer per kind of terrain, a tile number per hex,
and the tilesets say for each number which Class the engine builds - that name is the terrain.

The bridge says what is there now; this says what the scenario starts with. Runs under any Python.
The output holds game content, so map\ stays out of git.
"""
import collections
import glob
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ElementTree

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'mod'))
import game
import hexes

CONTENT = os.path.join(game.GAME, 'hex_game', 'platoon_leader')
OUT = os.path.join(BASE, 'map')
FLIP_BITS = 0x1FFFFFFF  # Tiled keeps flip flags in the top three bits of a tile number


def entry(row):
    """['MapObjective', ['map_xy', [17, 6]], ['owner', 'AxisPlayer']] ->
    {'name': 'MapObjective', 'map_xy': [17, 6], 'owner': 'AxisPlayer'}: a thing and what the file
    says about it. A key with more than one value keeps them as a list."""
    return {'name': row[0], **{r[0]: r[1] if len(r) == 2 else r[1:] for r in row[1:]}}


def read_scen(path):
    """key -> the list of values behind it, for every top level row of the file."""
    return {row[0]: row[1:] for row in read_json(path)}


def read_json(path):
    """A game data file: JSON, with comment lines the format does not know. Some of these files
    are not UTF-8 but Windows-1252; the game tries one and then the other, and so does this."""
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        text = raw.decode('cp1252')
    return json.loads('\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('//')))


def tiles(tmx_root, folder):
    """tile number -> (the Class the tileset gives that tile, its Height or None), over every
    tileset of the map. A tile the tileset draws but gives no Class is named after its tileset and
    place, so it stays visible as unnamed instead of passing for terrain."""
    out = {}
    for tileset in tmx_root.iter('tileset'):
        first = int(tileset.get('firstgid'))
        source = ElementTree.parse(os.path.join(folder, tileset.get('source'))).getroot()
        stem = os.path.basename(tileset.get('source'))[:-len('.tsx')]
        for place in range(int(source.get('tilecount'))):
            out[first + place] = ('unnamed %s %d' % (stem, place), None)
        for tile in source.iter('tile'):
            given = {p.get('name'): p.get('value') for p in tile.iter('property')}
            number = first + int(tile.get('id'))
            out[number] = (given.get('Class') or out[number][0],
                           int(given['Height']) if given.get('Height') else None)
    return out


def read_tmx(path):
    """{'width', 'height', 'hexes': {'x,y': {'terrain': {layer: class name}, 'class': c, 'height': n}}}.
    Empty layers are left out. 'class' is the class of the hex the game builds, without the region
    it puts in front: that of the last tile, in the order of the layers, whose class is a hex's,
    or a town or city where the buildings layer puts one. The height is that hex tile's."""
    root = ElementTree.parse(path).getroot()
    known = tiles(root, os.path.dirname(path))
    width, height = int(root.get('width')), int(root.get('height'))
    hexes = {}
    for layer in root.iter('layer'):
        numbers = [int(n) & FLIP_BITS for n in layer.find('data').text.replace('\n', '').split(',') if n]
        for i, number in enumerate(numbers):
            if number:
                spot = hexes.setdefault('%d,%d' % (i % width, i // width),
                                        {'terrain': {}, 'class': None, 'height': None})
                name, tile_height = known[number]
                spot['terrain'][layer.get('name')] = name
                if name.endswith('Hex'):
                    spot['class'], spot['height'] = name, tile_height
                elif layer.get('name') == 'Buildings' and name.startswith(('Town', 'City')):
                    spot['class'] = name[:4] + 'Hex'
    return {'width': width, 'height': height, 'hexes': hexes}


def nicknames():
    """unit class name -> the short name the game shows for it, from the unit table the game
    loads. A class without one takes that of the nearest parent that has."""
    table = read_json(os.path.join(CONTENT, 'data', 'default', 'unit_class_defs_2.json'))['UnitClasses']
    classes = {key.rpartition('/')[2]: body for row in table.values() for key, body in row.items()}

    def nickname(name, seen=()):
        body = classes.get(name)
        if body is None or name in seen:  # a parent outside the table, or one named like its child
            return None
        own = body['attributes'].get('user_nickname')
        return own or next(filter(None, (nickname(p, (*seen, name)) for p in body['parentCls'])), None)

    return {name: nickname(name) for name in classes}


def scenarios():
    """(campaign, name, path) for every scenario on disk."""
    for path in sorted(glob.glob(os.path.join(CONTENT, 'scenarios', '*', '*.scen'))):
        yield os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-len('.scen')], path


def player(row, names):
    """A player with its units by name: where each stands, how it faces, when it enters, and the
    short name the game shows for it."""
    rest = [r for r in row[1:] if r[0] != 'units_descrip']
    units = [entry(u) for r in row[1:] if r[0] == 'units_descrip' for u in r[1:]]
    for unit in units:
        unit['nickname'] = names.get(unit['name'])
    return {**entry([row[0], *rest]), 'units': units}


def world(campaign, name, path, names):
    """One scenario as it starts: the facts, the objectives, both sides, and the map under them.
    What a scenario leaves out is left out here too."""
    scen = read_scen(path)
    out = {'campaign': campaign, 'scenario': name}
    for key in ('scen_player_descrip', 'date', 'region_name', 'final_game_turn_n', 'training_scen_f'):
        if key in scen:
            (out[key],) = scen[key]
    out['story_tags'] = scen.get('story_tags', [])
    out['conditions'] = dict(scen.get('conditions_descrip', []))
    out['victory'] = {key: scen[key] for key in ('vcs_descrip', 'mission_optional_vc_level_txt_dct',
                                                 'men_optional_vc_level_txt_dct') if key in scen}
    out['objectives'] = [entry(o) for o in scen.get('objectives_descrip', [])]
    out['players'] = [player(p, names) for p in scen['players_descrip']]
    (folder,), (filename,) = scen['map_folder_name'], scen['map_descrip']
    out['map'] = {'file': filename, **read_tmx(os.path.join(CONTENT, 'maps', folder, filename))}
    return out


def show(scen):
    spots = scen['map']['hexes'].values()
    terrain = collections.Counter(c for spot in spots for c in spot['terrain'].values())
    heights = collections.Counter(spot['height'] for spot in spots)
    placed = [u['map_xy'] for side in scen['players'] for u in side['units'] if 'map_xy' in u]
    print('%s\\%s  %s' % (scen['campaign'], scen['scenario'], scen.get('date')))
    print(scen.get('scen_player_descrip', ''))
    print('map %s, %d by %d hexes, last turn %s' % (scen['map']['file'], scen['map']['width'],
                                                     scen['map']['height'], scen.get('final_game_turn_n')))
    print('conditions: %s' % ', '.join('%s %s' % kv for kv in scen['conditions'].items()))
    for side in scen['players']:
        print('%s, %d units:' % (side['name'], len(side['units'])))
        for unit in side['units']:
            print('  %-34s %-16s at %-9s %s' % (
                unit['name'], unit['nickname'], unit.get('map_xy', 'nowhere'),
                'a wreck from the start' if unit.get('start_destroyed_f')
                else 'enters turn %s' % unit.get('turn_of_entry', 1)))
    for objective in scen['objectives']:
        print('objective %s at %s, held by %s, %s of the first unit on the map' % (
            objective['name'], objective.get('map_xy'), objective.get('owner', 'nobody'),
            hexes.where(placed[0], objective['map_xy'])))
    print('terrain, most common first: %s' % ', '.join('%s %d' % kv for kv in terrain.most_common(12)))
    print('hexes per height: %s' % ', '.join('%s: %d' % kv for kv in sorted(heights.items(), key=str)))


def main(words):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    names = nicknames()
    if words[:1] == ['build']:
        shutil.rmtree(OUT, ignore_errors=True)  # our own output, rebuilt whole
        written = 0
        for campaign, name, path in scenarios():
            try:
                scen = world(campaign, name, path, names)
            except FileNotFoundError as missing:  # a developer's test scenario without its map
                print('skipped %s\\%s: %s is not on disk'
                      % (campaign, name, os.path.basename(missing.filename)))
                continue
            os.makedirs(os.path.join(OUT, campaign), exist_ok=True)
            with open(os.path.join(OUT, campaign, name + '.json'), 'w', encoding='utf-8') as f:
                json.dump(scen, f, indent=1, ensure_ascii=False)
            written += 1
        print('%d scenarios written under %s' % (written, OUT))
    elif words:
        (found,) = [s for s in scenarios() if s[1] == words[0]]
        show(world(*found, names))
    else:
        for campaign, name, path in scenarios():
            scen = read_scen(path)
            print('%-14s %-32s %-11s map %s' % (campaign, name, scen.get('date', ['no date'])[0],
                                                 scen['map_descrip'][0]))


if __name__ == '__main__':
    main(sys.argv[1:])
