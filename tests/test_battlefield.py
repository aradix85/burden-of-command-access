"""Walking the battlefield without a game: the lists of places, and what the cursor and Enter do with a
map that only knows its hexes. What the game answers is measured in the running game; see
reports/slagveld.md."""
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import battlefield  # noqa: E402
import ground  # noqa: E402
import keys  # noqa: E402
import places  # noqa: E402
import speech  # noqa: E402


class Rect:
    """Where a hex is drawn: its middle is its place on the map, its top just above that."""

    def __init__(self, column, row):
        self.center, self.centerx, self.top, self.height = (column, row), column, row - 0.4, 0


class Hex:
    def __init__(self, column, row):
        self.xy, self.reachable, self.shootable, self.here = (column, row), True, False, []

    def get_map_xy(self):
        return self.xy

    def showing_reachable_p(self):
        return self.reachable

    def showing_shootable_p(self):
        return self.shootable

    def get_RefI_draw_rect(self):
        return Rect(*self.xy)

    def get_alive_USIs(self):
        return self.here


class Unit:
    """A unit and its sprite in one."""

    def __init__(self, name, hers=True, revealed=True, leads=False):
        self.name, self.hers, self.revealed, self.leads = name, hers, revealed, leads

    def get_UnitI(self):
        return self

    get_USI = get_SmallPortraitSpriteI = get_UnitI

    def get_special_action_state(self):
        return None

    def find_special_action_ButtonI_by_state(self, state):
        return None

    def human_owned_p(self):
        return self.hers

    def ObserverI_revealed_p(self):
        return self.revealed

    def LdrI_p(self):
        return self.leads


class Map:
    """Three by three hexes and the game's mouse on them. Over an enemy it puts up the combat screen."""

    def __init__(self):
        self.hexes = {(column, row): Hex(column, row) for column in range(3) for row in range(3)}
        self.selected, self.armed, self.locked, self.button_on = [], False, False, False
        self.covered = {}  # a point on the screen: the hex in front of the one that lies there
        self.moused_over_SpriteI, self.screen, self.pointed = None, False, []

    def get_HSI(self, column, row):
        return self.hexes.get((column, row))

    def get_HSI_from_OffScrnI_xy(self, spot, _top):
        return self.covered.get(spot) or self.hexes[spot[0], round(spot[1])]

    def process_mouse_over(self, spot):
        there = self.get_HSI_from_OffScrnI_xy(spot, True)
        self.pointed.append(there.xy)
        if any(not unit.hers for unit in there.here):
            self.screen, self.moused_over_SpriteI = True, self

    def cleanup_after_mouse_over(self):
        self.screen = False

    def get_HUDI(self):
        return self.screen

    def update_moused_over_HSI(self, _nothing):
        pass

    def update_moused_over_SpriteI(self, sprite):
        self.moused_over_SpriteI = sprite

    def get_selected_USIs(self):
        return self.selected

    def any_selected_special_action_p(self):
        return self.armed

    def get_selected_USIs_HSI(self):
        return None

    def chk_GUII_locked_on_click_and_warn_p(self):
        return self.locked

    def GUII_locked_p(self):
        return self.locked or self.button_on

    def VCsButton_selected_p(self):
        return self.button_on


@pytest.fixture
def heard(monkeypatch):
    monkeypatch.setattr(ground, 'wanted', lambda option: False)
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    return recorder.spoken


@pytest.fixture
def battle(heard, monkeypatch):
    """The cursor in the middle; battle.clicks is what reached the mouse."""
    game_map, clicks = Map(), []
    monkeypatch.setattr(ground, 'anchor', lambda: game_map.get_HSI(1, 1))
    monkeypatch.setattr(ground, 'line', lambda there: 'hex %d %d' % there.xy)
    monkeypatch.setattr(ground, 'every', game_map.hexes.values)
    monkeypatch.setattr(ground, 'stops', lambda men, there: ([], 0))
    monkeypatch.setattr(battlefield.units, 'brief', lambda unit: unit.name)
    battle = battlefield.Battlefield(game_map)
    battle.game_map = game_map  # it only holds a weak one itself
    battle.clicks = clicks
    battle.walking = True  # she has moved the cursor: what Enter does without that has tests of its own
    monkeypatch.setattr(battlefield.choices, 'now', lambda battle: [])
    monkeypatch.setattr(battle, '_click', lambda button, on: clicks.append((button, battle._spot())))
    return battle


def press(battle, command):
    """A key; the cursor counts as moved, whatever the key before did with it."""
    battle.walking = True
    games_part = battle.do(command, 'event')
    if games_part:
        games_part()


def test_the_cursor_goes_a_row_or_a_column_points_the_mouse_there_and_stops_silently_at_the_edge(battle, heard):
    for command in ('north', 'north', 'west', 'south', 'east'):
        press(battle, command)
    assert heard == ['hex 1 0', 'hex 0 0', 'hex 0 1', 'hex 1 1']
    assert battle.game_map.pointed == [(1, 0), (0, 0), (0, 1), (1, 1)]


def test_a_hex_behind_a_hill_is_pointed_at_and_clicked_where_it_still_shows(battle):
    battle.game_map.covered[1, 0] = battle.game_map.get_HSI(1, 1)
    battle.game_map.selected = [Unit('squad')]
    press(battle, 'north')
    press(battle, 'act')
    assert set(battle.game_map.pointed) == {(1, 0)} and battle.clicks == [('Right', (1, -0.4))]


def test_the_combat_screen_does_not_stay_when_she_steps_on_an_enemy_or_has_fired(battle):
    battle.game_map.get_HSI(1, 0).here = [Unit('enemy', hers=False)]
    battle.game_map.selected = [Unit('squad')]
    press(battle, 'north')
    assert not battle.game_map.screen and battle.game_map.moused_over_SpriteI is None
    press(battle, 'act')
    assert not battle.game_map.screen and battle.clicks == [('Right', (1, 0))]


def test_enter_selects_her_own_unit_and_anywhere_else_acts_with_the_selection(battle, heard):
    battle.game_map.get_HSI(1, 1).here = [Unit('enemy', hers=False), Unit('leader', leads=True), Unit('squad')]
    press(battle, 'act')
    battle.game_map.selected = [Unit('squad')]
    press(battle, 'north')
    press(battle, 'act')
    assert battle.clicks == [('Left', (1, 1)), ('Right', (1, 0))]


def test_what_the_game_says_about_a_selection_is_not_cut_off_by_who_is_selected(battle, heard, monkeypatch):
    battle.game_map.get_HSI(1, 1).here = [Unit('squad')]
    monkeypatch.setattr(battle, '_click', lambda button, on: speech.say('squad: not leading this round'))
    press(battle, 'act')
    assert heard == ['squad: not leading this round', 'nothing selected']
    assert speech._client.cancels == 1  # before the game spoke


def test_while_the_game_is_busy_nothing_is_clicked_and_one_of_the_two_says_so(battle, heard, monkeypatch):
    battle.game_map.locked, battle.game_map.selected = True, [Unit('squad')]
    press(battle, 'act')
    battle.game_map.get_HSI(1, 1).here = [Unit('squad')]
    press(battle, 'act')
    assert battle.clicks == [] and heard == ['wait, something is still going on'] * 2
    monkeypatch.setattr(battle.game_map, 'chk_GUII_locked_on_click_and_warn_p',
                        lambda: battlefield.news.add('line', None, 'AI thinking!') or True)
    press(battle, 'act')
    assert heard[2:] == ['AI thinking!']


def test_a_button_of_the_screen_that_is_still_on_is_named_as_the_reason(battle, heard):
    battle.game_map.button_on, battle.game_map.selected = True, [Unit('squad')]
    for command in ('act', 'attack'):
        press(battle, command)
    assert battle.clicks == [] and heard == ['a button for the victory conditions is still on, F3 leads to it'] * 2


def test_with_an_order_active_or_with_shift_enter_acts_on_her_own_unit_too(battle):
    battle.game_map.get_HSI(1, 1).here = [Unit('squad')]
    battle.game_map.selected = [Unit('leader')]
    press(battle, 'act there')
    battle.game_map.armed = True
    press(battle, 'act')
    assert battle.clicks == [('Right', (1, 1))] * 2


def test_acting_with_nothing_selected_says_so_and_leaves_the_game_alone(battle, heard):
    for command in ('act', 'attack', 'fire'):
        press(battle, command)
    assert heard == ['no unit selected'] * 3 and battle.clicks == []


def test_only_without_a_selection_is_that_the_reason_that_there_are_no_orders(battle, heard):
    class Row(Unit):
        SpecialActionsRowI = SpecialActionsRowSecondaryI = None  # hidden while the game is busy

    press(battle, 'orders')
    battle.game_map.selected = [Row('squad')]
    press(battle, 'orders')
    press(battle, 'rest')
    assert heard == ['no unit selected', 'no orders to give now', 'no orders to give now']


def test_a_hex_that_is_too_far_offers_the_stops_on_the_way_and_enter_there_walks(battle, heard, monkeypatch):
    far, stop = battle.game_map.get_HSI(1, 2), battle.game_map.get_HSI(0, 1)
    far.reachable = False
    battle.game_map.selected = [Unit('squad')]
    monkeypatch.setattr(ground, 'stops', lambda men, there: ([(1, stop)], 7) if there is far else ([], 0))
    press(battle, 'south')
    press(battle, 'act')
    assert heard[-1] == '1 of 7 steps, hex 0 1' and battle.clicks == []
    keys.chosen(0)()
    assert battle.clicks == [('Right', (0, 1))] and battle.hex is stop
    battle.game_map.armed = True   # an order for a far hex is the game's to judge
    press(battle, 'to unit')
    battle.hex.reachable = False
    press(battle, 'act')
    assert battle.clicks[-1] == ('Right', (1, 1))


class Button:
    """The button of an order on one unit."""

    def __init__(self, state):
        self.special_action_state = state

    def selected_p(self):
        return True

    def gen_mouse_over_title_txt(self):
        return 'Bolster:'


def test_an_order_that_becomes_active_is_said_once_and_its_end_only_when_a_later_key_takes_it_back(
        battle, heard, monkeypatch):
    monkeypatch.setattr(battlefield.items.Item, 'brief', lambda item: 'Bolster, selected')
    pair = [Button('bolster'), Button('bolster')]

    def during(key_press, act, here=True):
        monkeypatch.setattr(keys, 'pressing', key_press)
        if here and key_press:
            battle.asked = key_press
        for button in pair:
            act(button)

    during(1, battle.armed)
    during(2, battle.released)
    assert heard == ['Bolster, selected', 'Bolster, off']
    during(3, battle.armed)
    during(3, battle.released)   # one target only: carried out at once
    during(4, battle.armed)
    during(0, battle.released)   # carried out by itself, a moment later
    during(5, battle.armed)
    during(6, battle.released, here=False)  # by a choice in the dialog it opened
    during(7, battle.armed)
    battle.giving = True         # by Enter on the target
    during(8, battle.released)
    assert heard[2:] == ['Bolster, selected'] * 4


def test_escape_that_ends_the_selection_says_so(battle, heard):
    battle.game_map.selected = [Unit('squad')]
    battle.cancelling()
    battle.cancelled()           # it took back an order: the squad is still selected
    assert heard == []
    battle.cancelling()
    battle.game_map.selected = []
    battle.cancelled()
    battle.cancelling()
    battle.cancelled()           # this one opened the menu
    assert heard == ['nothing selected']


def test_who_stands_hidden_on_a_hex_is_not_named_and_a_leader_comes_after_his_men(battle):
    there = battle.game_map.get_HSI(1, 1)
    there.here = [Unit('sniper', hers=False, revealed=False), Unit('tank', hers=False),
                  Unit('Lt. Wilson', leads=True), Unit('squad')]
    assert [unit.name for unit in ground.standing(there)] == ['squad', 'Lt. Wilson', 'tank']


class Place:
    def __init__(self, key):
        self.key = key


@pytest.fixture
def kinds(monkeypatch):
    kinds = {'units': ['a', 'b', 'c'], 'enemies': [], 'targets': ['t']}
    monkeypatch.setattr(places, 'KINDS', {kind: lambda kind=kind: [*map(Place, kinds[kind])] for kind in kinds})
    return kinds


def test_a_list_starts_at_its_first_line_and_its_ends_are_silent(kinds):
    lists = places.Places()
    assert [place and place.key for place in map(lists.step, (1, 1, 1, 1, -1))] == ['a', 'b', 'c', None, 'b']


def test_a_place_is_found_back_in_a_list_that_changed_and_one_that_is_gone_starts_anew(kinds):
    lists = places.Places()
    lists.step(1), lists.step(1)
    kinds['units'] = ['x', 'a', 'b', 'c']
    assert lists.step(1).key == 'c'
    kinds['units'] = ['x', 'a']
    assert lists.step(1).key == 'x'


def test_another_kind_says_its_name_and_number_and_an_empty_one_is_passed_over(kinds):
    lists = places.Places()
    said, place = lists.change(1)
    assert said == 'targets, 1' and place.key == 't'
    assert lists.change(1)[1].key == 'a' and lists.change(-1)[1].key == 't'


def test_targets_are_enemies_to_fire_at_and_her_own_men_to_help_not_every_hex_in_range(battle, monkeypatch):
    class Marked(Hex):
        def __init__(self, column, mark, *here):
            super().__init__(column, 0)
            self.mark, self.here = mark, here

        def marker_showing_p(self, mark):
            return mark == self.mark

    monkeypatch.setattr(ground, 'every', lambda: [
        Marked(0, 'shootable'), Marked(1, 'shootable', Unit('squad')), Marked(2, 'shootable', Unit('tank', hers=False)),
        Marked(3, 'bene', Unit('squad')), Marked(4, 'reachable', Unit('tank', hers=False))])
    assert [place.words for place in places._targets()] == ['tank, can be fired at', 'squad, can be helped']


def test_what_lies_along_a_hex_is_said_once_per_kind_with_its_sides_and_a_drawn_edge_is_not():
    class Edge:
        def __init__(self, key):
            self.terrain_key = key

    class Ground:
        EdgeIs_lss = [[Edge('heavy_hedge')], [Edge(''), Edge('heavy_hedge')], [], [Edge('stream')], [], []]
        RoadIs = [type('Road', (), {'terrain_key': 'dirt', 'edges': '25'})]

    assert ground.along(Ground) == ['heavy hedge north, north-east', 'stream south',
                                    'dirt road south-east, north-west']


@pytest.fixture
def armies(monkeypatch):
    monkeypatch.setattr(ground, 'wanted', lambda option: False)
    """Two platoons and two enemies, each enemy nearest to another of them."""
    class Platoon(str):
        get_immediate_org_name_for_user = str.__str__

    class Soldier(Unit):
        def __init__(self, name, xy, platoon=None, hers=True):
            super().__init__(name, hers)
            self.xy, self.platoon = xy, platoon

        def get_map_xy(self):
            return self.xy

        def get_HexI(self):
            return self

        def get_HSI(self):
            return Hex(*self.xy)

        def get_immediate_OrgI(self):
            return self.platoon

        def find_immediate_OrgI_LdrI(self, _on_map):
            return None

        def activatable_p(self):
            return True

        def spent_p(self):
            return self.name == 'c'

        def find_threatening_revealed_enemy_HexIs(self):
            return self.name == 'a'

    first, second = Platoon('1st Platoon'), Platoon('2nd Platoon')
    hers = [Soldier('a', (0, 0), first), Soldier('b', (4, 0), second), Soldier('c', (5, 0), second)]
    theirs = [Soldier('far', (9, 0), hers=False), Soldier('close', (0, 1), hers=False)]
    for name in ('brief', 'name'):
        monkeypatch.setattr(places.units, name, lambda unit: unit.name)
    monkeypatch.setattr(ground, 'cover', lambda there: None)
    monkeypatch.setattr(ground, 'where', lambda there: 'from the selected one')
    monkeypatch.setattr(places, 'own', lambda: hers)
    monkeypatch.setattr(places, 'enemies', lambda: theirs)


def test_an_enemy_is_placed_by_the_unit_of_hers_it_is_nearest_to_and_the_nearest_comes_first(armies):
    assert [place.line() for place in places.KINDS['enemies']()] == ['close, 1 hex south of a', 'far, 4 hexes east of c']


def test_what_lands_on_a_unit_is_on_it_and_not_so_many_hexes_from_it(armies):
    assert places.beside(Hex(0, 0), places.own()[0]) == 'on a'


def test_every_enemy_counts_with_one_platoon(armies):
    assert [group.line() for group in places.groups()] == [
        '1st Platoon, 1 unit, against 1 enemy, the nearest at 1 hex, the enemy can fire at 1 of them',
        '2nd Platoon, 2 units, 1 can still act, against 1 enemy, the nearest at 4 hexes']


def test_behind_a_platoon_stand_its_units_with_their_nearest_enemy_and_then_the_enemies(armies):
    assert [place.line() for place in places.groups()[1].places()] == [
        'b, far 5 hexes east', 'c, far 4 hexes east', 'far, 4 hexes east of c']


@pytest.fixture
def war(battle, armies, monkeypatch):
    """The two platoons with a map that says who can fire: b at both enemies, a at the close one, and the
    close one at a. war is the battle; taken is what each unit was sent to do."""
    far, close = places.enemies()
    can = {'a': [close], 'b': [far, close], 'c': []}
    monkeypatch.setattr(places, 'reach_of', lambda unit, foe, look: ([], True))   # but only a has the order for it

    class Assault:
        def disabled_p(self):
            return False

    monkeypatch.setattr(places.own()[0], 'find_special_action_ButtonI_by_state', lambda state: Assault())
    for unit in places.own():
        monkeypatch.setattr(unit, 'shoot_poss_any_TargetI_p', lambda men, here, there, unit=unit: men[0] in can[unit.name],
                            raising=False)
        monkeypatch.setattr(unit, 'find_threatening_revealed_enemy_HexIs',
                            lambda unit=unit: [close] if unit.name == 'a' else False)
    monkeypatch.setattr(places.Field, 'glance', lambda field: 'the glance')
    monkeypatch.setattr(places, 'winning', list)
    monkeypatch.setattr(places, 'held', lambda: (0, 0))
    monkeypatch.setattr(places.units, 'exchange', lambda men, foe: 'expected')
    monkeypatch.setattr(battle, '_spot', lambda: battle.hex.xy)  # the map of these tests has no such hexes

    class End:
        """The game's button that ends the round."""
        TurnStatusDisplayButtonI = property(lambda end: end)

        def primary_game_turn_might_be_done_if_pass_p(self):
            return True

        def gen_mouse_over_title_txt(self):
            return 'WARNING: May End Turn'

    monkeypatch.setattr(ground, 'view', End)
    return battle


def pick(line=None):
    """Enter on the line that starts so, or on the one she is on."""
    if line:
        keys.reading.at = [one.startswith(line) for one in keys.reading.lines].index(True)
    games_part = keys.LIST_ACTS['pick']('map', None)
    if games_part:
        games_part()


def escape():
    keys.LIST_ACTS['close']('map', None)


def test_the_nearest_enemy_that_matters_comes_first_and_says_who_can_fire_at_whom(war):
    field = places.Field()
    assert [unit.name for unit in field.able] == ['a', 'b']   # c has done all it could this round
    assert [[foe.name for foe in foes] for foes in field.matter()] == [['close', 'far'], []]
    assert field.about(places.enemies()[1]) == (
        'close, 1 hex south of a, 2 of your units can fire at it, it can fire at 1 of yours')


def test_enter_goes_from_the_field_to_a_platoon_to_a_unit_and_escape_goes_back(war, heard):
    press(war, 'field')
    pick()
    assert heard == ['the glance'] * 2   # nothing behind it: it is read again
    pick('2nd Platoon')
    assert heard[-1].startswith('b, far')
    escape()
    assert heard[-1].startswith('2nd Platoon')
    pick()
    pick('b')
    assert war.clicks == [('Left', (4, 0))]


def test_an_enemy_opens_as_who_can_fire_at_him_at_whom_he_can_and_who_could_come(war, heard):
    war.game_map.armed = False
    press(war, 'field')
    pick('close')
    assert keys.reading.lines == [
        'close, 1 hex south of a, 2 of your units can fire at it, it can fire at 1 of yours',
        'fire with a, expected', 'assault it with a',
        '2nd Platoon, 1 of them can fire at it', 'it can fire at 1 of yours']
    pick('2nd Platoon')
    assert keys.reading.lines == ['fire with b, expected']
    escape()
    pick('it can fire at')
    assert keys.reading.lines == ['a']


def test_who_cannot_fire_at_him_now_but_could_from_somewhere_is_offered_with_those_places(war, heard, monkeypatch):
    far = places.enemies()[0]
    monkeypatch.setattr(places, 'reach_of', lambda unit, foe, look: ([('a place', False, False)] * 2 * look, False))
    lines = battlefield.choices.against(war, far)
    assert [line.words for line in lines[1:]] == ['fire with b, expected', '1st Platoon, none of them can fire at it yet']
    lines[2].do()
    assert heard[-1] == 'move a, 2 places from where it can fire at it'


def test_after_a_shot_at_him_enter_comes_back_to_the_same_enemy_until_she_leaves_him(war, heard, monkeypatch):
    monkeypatch.setattr(war, '_take', lambda unit: True)
    press(war, 'field')
    pick('close')
    pick('2nd Platoon')
    pick('fire with b')
    assert war.clicks == [('Right', (0, 1))]
    games_part = war.do('act', 'event')
    assert games_part is None and heard[-1].startswith('close, ')
    escape()   # from his list to the whole battle again
    assert heard[-1] == 'the glance'
    escape()
    war.do('act', 'event')
    assert heard[-1] == 'the glance'


def test_an_enemy_who_is_gone_does_not_hold_her(war, heard, monkeypatch):
    war.foe, war.walking = Unit('dead', hers=False), False
    war.do('act', 'event')
    assert heard[-1] == 'the glance'


def test_an_enemy_who_left_while_his_list_was_open_is_not_walked_after(war, heard, monkeypatch):
    monkeypatch.setattr(war, '_take', lambda unit: True)
    press(war, 'field')
    pick('close')
    monkeypatch.setattr(places, 'enemies', list)
    pick('2nd Platoon')
    pick('fire with b')
    assert war.clicks == [] and heard[-1] == 'that enemy is no longer in sight'


def test_the_last_line_of_the_field_ends_the_round_and_carries_the_games_warning(war, heard, monkeypatch):
    ended = []
    monkeypatch.setattr(war.game_map, 'get_ModelI', lambda: war.game_map, raising=False)
    monkeypatch.setattr(war.game_map, 'curr_PlayerI_end_player_round', lambda: ended.append(1), raising=False)
    press(war, 'field')
    assert keys.reading.lines[-1] == 'end your round, WARNING: May End Turn'
    pick('end your round')
    assert ended == [1]
    war.game_map.locked = True   # the enemy's round
    press(war, 'end round')
    assert ended == [1] and heard[-1] == 'wait, something is still going on'


def test_who_is_chosen_already_is_not_clicked_again_and_who_is_refused_opens_no_list(war, heard, monkeypatch):
    a, b, _c = places.own()
    monkeypatch.setattr(battlefield.choices, 'now', lambda battle: [battlefield.choices.Choice('what they can do', None)])
    war.game_map.selected = [a]
    war.selecting(a)()
    assert war.clicks == [] and heard == ['what they can do']
    war.selecting(b)()()          # the game keeps a, and says nothing to it in this test
    assert war.clicks == [('Left', (4, 0))] and heard[1:] == ['b cannot be chosen now']


class Ordered(Unit):
    """A unit with one order, active until its button is clicked again."""
    HSM_labels = ['bene']

    def __init__(self, name):
        super().__init__(name)
        self.order = 'bolster'

    def get_special_action_state(self):
        return self.order

    def find_special_action_ButtonI_by_state(self, state):
        return self

    def selected_p(self):
        return self.order is not None

    def click(self):
        self.order = None


def test_with_an_order_active_enter_lists_who_it_can_go_to_and_escape_takes_it_back(battle, heard, kinds, monkeypatch):
    monkeypatch.setattr(places, 'KINDS', {'targets': lambda: [places.Place(battle.hex, 'the squad')]})
    monkeypatch.setattr(ground, 'where', lambda there: None)
    leader = Ordered('leader')
    battle.game_map.selected, battle.game_map.armed, battle.walking = [leader], True, False
    battle.do('act', 'event')
    assert keys.reading.lines == ['the squad']
    escape()
    assert leader.order is None
    leader.order = 'bolster'
    monkeypatch.setattr(places, 'KINDS', {'targets': list})
    battle.walking = False
    battle.do('act', 'event')
    assert heard[-1] == 'nobody here it can be given to' and leader.order is None


def test_an_order_an_empty_hex_can_be_meant_with_says_how_and_enter_there_gives_it(battle, heard, monkeypatch):
    monkeypatch.setattr(places, 'KINDS', {'targets': list})
    leader = Ordered('leader')
    leader.HSM_labels = ['visible', 'shootable']
    battle.game_map.get_HSI(0, 0).shootable = True     # recon by fire marks such hexes, ordinary fire does not
    battle.game_map.selected, battle.game_map.armed, battle.walking = [leader], True, False
    battle.do('act', 'event')
    pick('another hex')
    assert heard[-1] == 'walk with the arrows to the hex you mean, and press enter'
    battle.do('north', 'event')
    battle.do('act', 'event')()
    assert battle.clicks == [('Right', (1, 0))]


def test_space_from_within_a_list_closes_it_so_that_enter_does_not_carry_out_an_old_line(war, heard, monkeypatch):
    monkeypatch.setattr(keys, 'walked', lambda key_map: war)
    press(war, 'field')
    bindings = {'anywhere': {}, 'in a list': {}, 'on the battlefield': {(32, False): 'end round'}}
    assert keys.command(32, False, bindings, keys.read_at) == 'end round' and keys.reading is None


def test_a_hex_says_its_column_and_row_only_when_the_player_has_that_setting_on(battle, monkeypatch):
    there = battle.game_map.get_HSI(1, 2)
    assert ground.where(there) == '1 hex south'
    monkeypatch.setattr(ground, 'wanted', lambda option: True)
    assert ground.where(there) == '1 hex south, column 1, row 2'


def test_while_the_game_is_loading_there_is_no_model_and_no_fault(monkeypatch):
    """The hint on the loading screen is spoken before the game has an interface."""
    model = object()
    shown = types.SimpleNamespace(get_ModelI=lambda: model)
    for engine, there in ((None, None), (types.SimpleNamespace(get_InterfaceI=lambda: None), None),
                          (types.SimpleNamespace(get_InterfaceI=lambda: shown), model)):
        for name in ('hex_game', 'hex_game.util'):
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
        monkeypatch.setitem(sys.modules, 'hex_game.util.gt_debug_utils',
                            types.SimpleNamespace(get_GEI_early=lambda engine=engine: engine))
        assert ground.model() is there
