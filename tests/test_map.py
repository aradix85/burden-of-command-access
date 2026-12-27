"""The map reader, on a scenario row and a two-by-two map made up here: no game files needed."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import map as world_map  # noqa: E402

TILESET = '''<tileset name="t" tilecount="3">
 <tile id="0"><properties><property name="Class" value="ClearSimple0Hex"/>
  <property name="Height" value="2"/></properties></tile>
 <tile id="1"><properties><property name="Class" value=""/></properties></tile>
</tileset>'''
MAP = '''<map width="2" height="2">
 <tileset firstgid="1" source="ground.tsx"/>
 <tileset firstgid="4" source="woods.tsx"/>
 <layer name="Background"><data encoding="csv">1,2,
3,1</data></layer>
 <layer name="Natural Overlays"><data encoding="csv">0,0,
0,2147483652</data></layer>
</map>'''
OVERLAID = '''<map width="2" height="1">
 <tileset firstgid="1" source="ground.tsx"/>
 <tileset firstgid="4" source="beach.tsx"/>
 <tileset firstgid="7" source="town.tsx"/>
 <layer name="Background"><data encoding="csv">1,1</data></layer>
 <layer name="Natural Overlays"><data encoding="csv">4,0</data></layer>
 <layer name="Buildings"><data encoding="csv">0,7</data></layer>
</map>'''


def test_an_entry_is_a_name_and_what_the_file_says_about_it():
    row = ['MapObjective', ['map_xy', [17, 6]], ['owner', 'AxisPlayer'], ['vps', ['Allied', 10], ['Axis', 10]]]
    assert world_map.entry(row) == {'name': 'MapObjective', 'map_xy': [17, 6], 'owner': 'AxisPlayer',
                                    'vps': [['Allied', 10], ['Axis', 10]]}


def test_a_player_carries_its_units_by_name_even_when_there_is_one():
    row = ['AlliedPlayer', ['name', 'Blue'], ['units_descrip', ['UsWilson', ['turn_of_entry', 99]]]]
    assert world_map.player(row, {'UsWilson': 'Lt Wilson'}) == {'name': 'Blue', 'units': [
        {'name': 'UsWilson', 'turn_of_entry': 99, 'nickname': 'Lt Wilson'}]}


def test_a_map_names_the_terrain_of_each_hex_per_layer(tmp_path):
    (tmp_path / 'ground.tsx').write_text(TILESET, encoding='utf-8')
    (tmp_path / 'woods.tsx').write_text(TILESET.replace('ClearSimple0Hex', 'LightWoods'), encoding='utf-8')
    (tmp_path / 'tiny.tmx').write_text(MAP, encoding='utf-8')
    assert world_map.read_tmx(str(tmp_path / 'tiny.tmx')) == {'width': 2, 'height': 2, 'hexes': {
        '0,0': {'terrain': {'Background': 'ClearSimple0Hex'}, 'class': 'ClearSimple0Hex', 'height': 2},
        # a Class that is empty names nothing, and a tile the tileset never describes
        '1,0': {'terrain': {'Background': 'unnamed ground 1'}, 'class': None, 'height': None},
        '0,1': {'terrain': {'Background': 'unnamed ground 2'}, 'class': None, 'height': None},
        # the overlay has its flip bit set; class and height are the background's
        '1,1': {'terrain': {'Background': 'ClearSimple0Hex', 'Natural Overlays': 'LightWoods'},
                'class': 'ClearSimple0Hex', 'height': 2},
    }}


def test_a_later_hex_tile_or_a_town_decides_what_the_hex_is(tmp_path):
    (tmp_path / 'ground.tsx').write_text(TILESET, encoding='utf-8')
    (tmp_path / 'beach.tsx').write_text(
        TILESET.replace('ClearSimple0Hex', 'BeachHex').replace('value="2"', 'value="0"'), encoding='utf-8')
    (tmp_path / 'town.tsx').write_text(TILESET.replace('ClearSimple0Hex', 'Town25'), encoding='utf-8')
    (tmp_path / 'tiny.tmx').write_text(OVERLAID, encoding='utf-8')
    hexes = world_map.read_tmx(str(tmp_path / 'tiny.tmx'))['hexes']
    assert (hexes['0,0']['class'], hexes['0,0']['height']) == ('BeachHex', 0)
    assert (hexes['1,0']['class'], hexes['1,0']['height']) == ('TownHex', 2)
