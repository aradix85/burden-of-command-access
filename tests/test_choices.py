"""The list of what a unit can do, without a game: which hexes are one place to her, in what order the places
come, and how she goes from a line into what lies behind it and back. What the game answers to it is measured
in the running game; see reports/slagveld.md."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import battlefield  # noqa: E402
import choices  # noqa: E402
import ground  # noqa: E402
import keys  # noqa: E402
import places  # noqa: E402
import speech  # noqa: E402


class Hex:
    """A hex and its ground in one."""

    def __init__(self, column, row, terrain='woods', cover='medium', danger=False):
        self.xy, self.terrain, self.cover, self.danger, self.reachable = (column, row), terrain, cover, danger, True

    def get_map_xy(self):
        return self.xy

    def get_HexI(self):
        return self

    def get_terrain_keys(self):
        return [self.terrain]

    def get_TerrainOverlayIs(self):
        return []

    def lkup_intrinsic_cover_name(self):
        return self.cover

    def marker_showing_p(self, mark):
        return self.danger

    def showing_reachable_p(self):
        return self.reachable


@pytest.fixture
def heard(monkeypatch):
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    monkeypatch.setattr(keys, 'reading', None)
    monkeypatch.setattr(ground, 'anchor', lambda: Hex(5, 5))
    monkeypatch.setattr(ground, 'signs', lambda there: [])
    monkeypatch.setattr(ground, 'everything', lambda there: ['all of %d %d' % there.xy])
    monkeypatch.setattr(places, 'enemies', list)
    monkeypatch.setattr(ground, 'wanted', lambda option: False)
    monkeypatch.setattr(places, 'ways', lambda men: set())
    return recorder.spoken


def test_hexes_that_touch_and_are_the_same_to_her_are_one_place_and_the_best_cover_comes_first(heard):
    grass = [Hex(5, 4, 'grass', 'no_cover')]
    near_wood, far_wood = [Hex(5, 6), Hex(5, 7)], [Hex(9, 5)]
    fired_at = [Hex(5, 8, danger=True)]  # beside the wood, but the enemy can fire there
    village = [Hex(3, 5, 'village', 'high')]
    found = choices.areas([*grass, *far_wood, *fired_at, *near_wood, *village])
    assert found == [village, near_wood, far_wood, fired_at, grass]


def test_where_the_story_points_comes_before_the_best_cover(heard, monkeypatch):
    there, wood = Hex(8, 5, 'grass', 'no_cover'), Hex(5, 6)
    monkeypatch.setattr(ground, 'signs', lambda one: ['Move the Leader here'] if one is there else [])
    assert choices.areas([wood, there]) == [[there], [wood]]


def test_the_hex_she_stands_on_is_no_place_to_go_to(heard, monkeypatch):
    here = Hex(5, 5)
    monkeypatch.setattr(ground, 'anchor', lambda: here)
    assert choices.areas([here]) == []


@pytest.fixture
def battle(heard):
    """A battle whose map is the wood of two hexes; battle.gone is where she went."""
    class Battle(battlefield.Battlefield):
        def __init__(self):
            self.gone = []

        def chosen(self):
            return ['the squad']

        def act_on(self, there):
            self.gone.append(there.xy)

    return Battle()


def test_a_place_of_several_hexes_opens_as_those_and_escape_and_right_lead_back_to_the_line(battle, heard, monkeypatch):
    monkeypatch.setattr(ground, 'every', lambda: [Hex(5, 4, 'village', 'high'), Hex(5, 6), Hex(5, 7)])
    keys.open_list(['opened before'], 'map')
    battle.offer(choices.go(battle))
    act = lambda name: keys.LIST_ACTS[name]('map', None)  # noqa: E731
    act('next')
    assert heard[-1].startswith('go to: ') and heard[-1].endswith('2 hexes together')
    wood = heard[-1]
    act('tell')
    assert heard[-1] == 'all of 5 6'
    act('close')
    assert heard[-1] == wood
    act('pick')
    assert heard[-1] == '1 hex south' and battle.gone == []
    act('close')
    assert heard[-1] == wood
    act('pick')
    act('next')
    act('pick')
    assert battle.gone == [(5, 7)]


def test_a_place_of_one_hex_is_gone_to_at_once(battle, monkeypatch):
    monkeypatch.setattr(ground, 'every', lambda: [Hex(5, 4, 'village', 'high')])
    battle.offer(choices.go(battle))
    keys.LIST_ACTS['pick']('map', None)
    assert battle.gone == [(5, 4)]


def test_a_way_the_enemy_can_fire_at_is_said_of_the_place_and_of_each_hex_in_it(battle, heard, monkeypatch):
    village, near, far = Hex(5, 4, 'village', 'high'), Hex(5, 6), Hex(5, 7)
    monkeypatch.setattr(ground, 'every', lambda: [village, near, far])
    monkeypatch.setattr(places, 'ways', lambda men: {village, far})
    lines = choices.go(battle)
    assert ['on the way' in line.words for line in lines] == [True, False]   # one of the two hexes of the wood is free
    lines[1].do()
    assert keys.reading.lines == ['1 hex south', '2 hexes south, the enemy can fire on the way']


def test_the_way_is_the_one_the_game_takes_round_the_danger_only_to_a_hex_without_any(monkeypatch):
    class Map:
        def get_MapI(self):
            return self

        def get_waypoint_HSIs(self):
            return []

        def calc_reachable_HexIs(self, men, start=None, avoid_enemy_targetable_f=False):
            routes = {'a': 'sa', 'fire': 'safire', 'c': ['s', 'fire', 'c'], 'd': ['s', 'fire', 'd'], 'deep': ['s', 'fire', 'deep']}
            danger = ['fire', 'deep']
            if avoid_enemy_targetable_f:
                routes = {'a': 'sa', 'c': ['s', 'a', 'c'], 'deep': ['s', 'a', 'deep']}
            return [*routes], {one: {'best_score_path': [*way]} for one, way in routes.items()}, ['foe'], {}, danger, {}, None

    monkeypatch.setattr(ground, 'view', Map)
    there, assaults = places._reach(['the squad'])
    assert there == {'a': (False, False), 'fire': (True, False), 'c': (False, False), 'd': (False, True),
                     'deep': (True, True)} and assaults == ['foe']
    assert places.ways(['the squad']) == {'d', 'deep'}
