"""The layer's keys without a game: which definitions get wrapped, what a wrapped one does with a
key, the list a player reads, and the lines that say which keys work. That the game's four
definitions are found and that a real key arrives is measured in the running game; see
reports/haken.md."""
import json
import os
import sys

import pytest

MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod')
sys.path.insert(0, MOD)
import keys  # noqa: E402
import sentences  # noqa: E402
import speech  # noqa: E402
from reading import MOVES, NOT_OURS, Reading  # noqa: E402

DOWN, UP = 'down', 'up'
OURS, OPEN, THEIRS, NEXT, PREVIOUS, FIRST, LAST, CLOSE, PICK, TELL = 7, 8, 5, 21, 22, 23, 24, 25, 26, 27
WALK, CHOOSE = 31, 32
NAMED = {'anywhere': {OURS: 'act', OPEN: 'open'},
         'on a screen': {WALK: 'act', CHOOSE: 'choose'},
         'in a list': {NEXT: 'next', PREVIOUS: 'previous', FIRST: 'first', LAST: 'last',
                       PICK: 'pick', TELL: 'tell', CLOSE: 'close'}}
BINDINGS = {where: {(key, False): act for key, act in named.items()} for where, named in NAMED.items()}

TEXTS = {'layer_keys': {'keys': 'which keys work here', 'next place': 'walk the places'},
         'key_names': {'.': 'period'},
         'modifiers': {'3': 'shift', '192': 'ctrl'},
         'game_keys': {'end_player_round': 'end the round', 'process_choice_n': 'choose',
                       'console_debug': None}}


@pytest.fixture
def heard():
    """A recorder in place of NVDA, no list open and no key held, put back afterwards."""
    recorder, previous = speech.Recorder(), speech._client
    keys.walked = lambda key_map: None  # no dialog and no screen of a game that is not there
    speech._client = recorder
    keys.reading = keys.read_at = None
    keys.taken.clear()
    yield recorder
    speech._client = previous
    keys.reading = keys.read_at = None
    keys.taken.clear()


@pytest.fixture
def maps(heard):
    """A root key map and one that overrides it and calls super, as the game's do; both wrapped.
    The key OPEN opens a list of three lines at the map it arrives at."""
    seen = []

    class Root:
        def process_key(self, _type, key, event, table=None):
            seen.append(('root', _type, key, event, table))
            return 'from the root'

    class Child(Root):
        def process_key(self, _type, key, event, table=None):
            seen.append(('child', _type, key, event, table))
            return super().process_key(_type, key, event, table=table)

    class Quiet(Root):
        pass

    acted = []
    acts = {**keys.LIST_ACTS, 'act': lambda key_map, event: acted.append(key_map),
            'open': lambda key_map, event: keys.open_list(['one', 'two', 'three'], key_map)}
    for cls in keys.definitions(Root):
        keys.wrap(cls, BINDINGS, acts, DOWN, lambda event: event == 'with shift')
    return Child, Quiet, seen, acted, acts


def tap(key_map, *pressed):
    for key in pressed:
        key_map.process_key(DOWN, key, 'event')
        key_map.process_key(UP, key, 'event')


def reached_the_game(seen):
    return [(who, kind, key) for who, kind, key, *_ in seen]


def test_only_classes_that_define_the_method_themselves_are_found():
    class Root:
        def process_key(self):
            pass

    class Inherits(Root):
        pass

    class Overrides(Inherits):
        def process_key(self):
            pass

    assert keys.definitions(Root) == [Root, Overrides]


def test_a_key_of_the_layer_acts_once_and_never_reaches_the_game(maps):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    assert child.process_key(DOWN, OURS, 'event') is None
    assert child.process_key(UP, OURS, 'event') is None
    assert acted == [child] and seen == []


def test_any_other_key_goes_through_unchanged(maps):
    Child, Quiet, seen, acted, acts = maps
    assert Child().process_key(DOWN, THEIRS, 'event', table='t') == 'from the root'
    assert seen == [('child', DOWN, THEIRS, 'event', 't'), ('root', DOWN, THEIRS, 'event', 't')]
    assert acted == []


def test_a_key_that_goes_to_the_game_does_not_stop_speech(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    tap(Child(), THEIRS)
    assert heard.cancels == 0


class Page:
    """A dialog or a screen: what it takes, what of its keys it leaves, and what every other key
    gives."""
    keys = 'on a screen'

    def __init__(self, takes=(), leaves=(), others=NOT_OURS):
        self.takes, self.leaves = takes.__contains__, leaves.__contains__
        self.others = lambda: others


def went_to_the_game(seen):
    return [key for who, kind, key in reached_the_game(seen) if (who, kind) == ('child', DOWN)]


def test_beside_a_dialog_only_the_keys_it_takes_are_the_layers(maps, monkeypatch):
    Child, Quiet, seen, acted, acts = maps
    monkeypatch.setattr(keys, 'walked', lambda key_map: Page(takes=['act'], leaves=['choose']))
    tap(Child(), WALK, CHOOSE, THEIRS)
    assert len(acted) == 1 and went_to_the_game(seen) == [CHOOSE, THEIRS]


def test_on_a_screen_no_key_reaches_the_game_unless_the_screen_leaves_it(maps, monkeypatch):
    Child, Quiet, seen, acted, acts = maps
    monkeypatch.setattr(keys, 'walked', lambda key_map: Page(takes=['act'], others=None))
    tap(Child(), WALK, CHOOSE, THEIRS, OURS)
    assert len(acted) == 2 and went_to_the_game(seen) == []
    monkeypatch.setattr(keys, 'walked', lambda key_map: Page(leaves=['choose'], others=None))
    tap(Child(), CHOOSE, THEIRS)
    assert went_to_the_game(seen) == [CHOOSE]


def test_while_she_types_the_other_keys_are_typed(maps, monkeypatch):
    Child, Quiet, seen, acted, acts = maps
    typed = []
    acts['type'] = lambda key_map, event: typed.append(event)
    monkeypatch.setattr(keys, 'walked', lambda key_map: Page(takes=['act'], others='type'))
    tap(Child(), THEIRS, CHOOSE, WALK, OURS)
    assert len(typed) == 2 and len(acted) == 2 and went_to_the_game(seen) == []


def test_a_map_that_inherits_the_method_is_covered_by_its_parent(maps):
    Child, Quiet, seen, acted, acts = maps
    quiet = Quiet()
    tap(quiet, OURS)
    assert acted == [quiet] and seen == []


def test_an_act_that_breaks_speaks_as_a_failure_and_the_next_key_still_works(maps, heard, capsys):
    Child, Quiet, seen, acted, acts = maps
    acts['act'] = lambda key_map, event: 1 / 0
    tap(Child(), OURS)
    assert heard.spoken == ['%s: %s, %s' % tuple(sentences.TEXTS['key_failed'])]
    assert 'ZeroDivisionError' in capsys.readouterr().err
    acts['act'] = lambda key_map, event: acted.append(key_map)
    tap(Child(), OURS)
    assert len(acted) == 1


def test_a_screen_that_breaks_when_asked_does_not_take_the_game_down(maps, heard, monkeypatch, capsys):
    Child, Quiet, seen, acted, acts = maps
    monkeypatch.setattr(keys, 'walked', lambda key_map: 1 / 0)
    tap(Child(), WALK)
    assert heard.spoken == ['%s: %s, %s' % tuple(sentences.TEXTS['key_failed'])]
    assert 'ZeroDivisionError' in capsys.readouterr().err


def test_a_fault_of_the_game_in_what_a_key_leads_to_is_the_games_own(maps, heard):
    Child, Quiet, seen, acted, acts = maps

    def the_games_part():
        json.loads('the game broke')

    acts['act'] = lambda key_map, event: the_games_part
    with pytest.raises(ValueError):
        Child().process_key(DOWN, OURS, 'event')
    assert heard.spoken == []


def test_a_fault_of_the_layer_in_there_does_not_take_the_game_down(maps, heard, monkeypatch, capsys):
    Child, Quiet, seen, acted, acts = maps
    monkeypatch.setattr(keys.hook, '_HERE', os.path.dirname(os.path.abspath(__file__)))  # a line of here is ours

    def the_games_part():
        return None.click()

    acts['act'] = lambda key_map, event: the_games_part
    Child().process_key(DOWN, OURS, 'event')
    assert len(heard.spoken) == 1 and seen == []


def test_an_open_list_is_walked_line_by_line_and_its_ends_are_silent(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    tap(Child(), OPEN, PREVIOUS, NEXT, NEXT, NEXT, PREVIOUS, LAST, FIRST)
    assert heard.spoken == ['one', 'two', 'three', 'two', 'three', 'one']
    assert seen == []


def test_every_line_of_a_list_answers_a_key_so_it_cuts_off_what_was_being_said(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    tap(Child(), OPEN, NEXT, CLOSE)
    assert len(heard.spoken) == 3 and heard.cancels == 3


def test_the_key_that_opens_a_list_starts_it_again_at_the_top(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    tap(Child(), OPEN, NEXT, OPEN, NEXT)
    assert heard.spoken == ['one', 'two', 'one', 'two']


def test_while_a_list_is_open_no_key_reaches_the_game_and_after_closing_they_do_again(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    tap(child, OPEN, THEIRS)
    assert seen == []
    tap(child, CLOSE)
    assert keys.reading is None and heard.spoken[-1] == sentences.TEXTS['list_closed']
    tap(child, THEIRS)
    assert reached_the_game(seen) == [('child', DOWN, THEIRS), ('root', DOWN, THEIRS),
                                      ('child', UP, THEIRS), ('root', UP, THEIRS)]


def test_a_list_is_gone_without_a_word_once_keys_arrive_at_another_key_map(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    tap(Child(), OPEN)
    dialog = Child()           # the game opened a dialog: keys now arrive at its map
    tap(dialog, THEIRS)
    assert keys.reading is None and heard.spoken == ['one']
    assert reached_the_game(seen)[0] == ('child', DOWN, THEIRS)


def test_enter_on_a_list_that_can_be_chosen_from_closes_it_and_runs_what_that_gives(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child, done = Child(), []
    keys.open_list(['one', 'two'], child, lambda number: lambda: done.append(number))
    tap(child, NEXT, PICK)
    assert done == [1] and keys.reading is None and seen == []
    tap(child, OPEN, PICK)      # a list to read only: Enter does nothing and it stays open
    assert keys.reading is not None and done == [1]


def test_escape_from_a_list_that_came_out_of_another_goes_back_to_the_line_it_came_from(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    keys.open_list(['one', 'two'], child,
                   lambda number: keys.open_list(['deeper'], child, came_from=keys.reopen()))
    tap(child, NEXT, PICK, CLOSE, PREVIOUS, CLOSE)
    assert heard.spoken == ['one', 'two', 'deeper', 'two', 'one', sentences.TEXTS['list_closed']]


def test_a_first_key_of_the_battlefield_works_from_within_a_list_too_and_its_others_do_not(maps, heard, monkeypatch):
    class Page:
        keys, first = 'on a screen', ('act',)

    monkeypatch.setattr(keys, 'walked', lambda key_map: Page)
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    keys.open_list(['one', 'two'], child)
    tap(child, CHOOSE, WALK)
    assert acted == [child] and seen == []


def test_what_opens_over_a_list_can_lead_back_to_it(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    acts['open'] = lambda key_map, event: keys.open_list(['the keys'], key_map, came_from=keys.again())
    keys.open_list(['one', 'two'], child)
    tap(child, NEXT, OPEN, CLOSE)
    assert heard.spoken == ['one', 'two', 'the keys', 'two'] and keys.reading.at == 1


def test_right_tells_more_about_the_line_and_is_silent_in_a_list_without_more(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child, asked = Child(), []
    keys.open_list(['one', 'two'], child, tell=asked.append)
    tap(child, NEXT, TELL)
    assert asked == [1] and keys.reading is not None
    tap(child, OPEN, TELL)
    assert asked == [1] and seen == []


def test_the_first_keys_are_named_by_what_they_do_and_only_the_last_line_leads_on():
    lines = sentences.first_keys({'return': 'act', 'q': 'field', 'd': 'hex'}, ('act', 'field'), sentences.TEXTS)
    assert [line.split()[0] for line in lines[:2]] == ['enter', 'q'] and not any(
        line.startswith('d ') for line in lines)
    assert lines[2:] == sentences.TEXTS['first_keys']


def test_a_key_named_with_shift_is_another_key_and_one_without_works_with_shift_too():
    named = {keys.parse(name, {'.': 46, 'f1': 1}.get): act
             for name, act in {'.': 'next', 'shift .': 'next kind', 'f1': 'keys'}.items()}
    assert [keys.find(named, 46, shift) for shift in (False, True)] == ['next', 'next kind']
    assert keys.find(named, 1, True) == 'keys' and keys.find(named, 99, True) is NOT_OURS


def test_a_key_the_game_makes_up_itself_carries_no_event_and_goes_through(heard):
    seen = []

    class Root:
        def process_key(self, _type, key, event):
            seen.append(key)

    keys.wrap(Root, BINDINGS, {}, DOWN, lambda event: event.mod)
    Root().process_key(DOWN, THEIRS, None)
    assert seen == [THEIRS] and heard.spoken == []


def test_an_empty_list_opens_nothing_and_stays_silent(maps, heard):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    keys.open_list([], child)
    tap(child, THEIRS)
    assert heard.spoken == [] and len(seen) == 4


def test_a_key_that_works_anywhere_works_in_a_list_too(maps):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    tap(child, OPEN, OURS)
    assert acted == [child]


def test_a_release_goes_where_its_press_went(maps):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    child.process_key(DOWN, THEIRS, 'event')   # the game got the press ...
    tap(child, OPEN)
    child.process_key(UP, THEIRS, 'event')     # ... so it gets the release, list or no list
    assert reached_the_game(seen) == [('child', DOWN, THEIRS), ('root', DOWN, THEIRS),
                                      ('child', UP, THEIRS), ('root', UP, THEIRS)]
    del seen[:]
    child.process_key(DOWN, CLOSE, 'event')    # the layer took the press that closed the list ...
    child.process_key(UP, CLOSE, 'event')      # ... so the game never sees that key come up
    assert seen == []


def test_a_release_that_never_arrived_does_not_cost_the_game_the_next_one(maps):
    Child, Quiet, seen, acted, acts = maps
    child = Child()
    tap(child, OPEN)
    child.process_key(DOWN, CLOSE, 'event')    # closes the list; its release is lost with the focus
    tap(child, CLOSE)                          # no list now: this whole key is the game's
    assert reached_the_game(seen) == [('child', DOWN, CLOSE), ('root', DOWN, CLOSE),
                                      ('child', UP, CLOSE), ('root', UP, CLOSE)]


def test_a_list_reads_from_the_top_and_stops_at_both_ends():
    reading = Reading(['a', 'b', 'c'])
    assert reading.line() == 'a' and reading.step(-1) is None
    assert [reading.step(1), reading.step(1), reading.step(1)] == ['b', 'c', None]
    assert reading.end(last=False) == 'a' and reading.end(last=True) == 'c'


def test_the_lines_name_the_layers_keys_first_then_the_games_in_table_order():
    lines = sentences.keys_lines([('f1', 'keys')],
                                 [('space', [], 'end_player_round'), ('1', [], 'process_choice_n'),
                                  ('2', [], 'process_choice_n')], TEXTS)
    assert lines == ['f1 which keys work here', 'space end the round', '1, 2 choose']


def test_a_key_that_is_a_mark_is_named_by_a_word():
    assert sentences.keys_lines([('.', 'next place'), ('shift .', 'next place')], [], TEXTS) == [
        'period, shift period walk the places']


def test_a_developers_function_is_left_out_and_an_unknown_method_is_heard_by_its_name():
    lines = sentences.keys_lines([], [('x', [], 'console_debug'), ('f7', [], 'brand_new_thing')],
                                 TEXTS)
    assert lines == ['f7 brand new thing']


def test_modifiers_the_game_asks_for_are_named_before_the_key():
    assert sentences.keys_lines([], [('l', [3, 192], 'end_player_round')], TEXTS) == [
        'shift ctrl l end the round']


def test_a_key_bound_on_pressing_and_on_releasing_is_named_once():
    lines = sentences.keys_lines([], [('left alt', [], 'end_player_round'),
                                      ('left alt', [], 'end_player_round')], TEXTS)
    assert lines == ['left alt end the round']


def test_the_key_file_names_only_commands_that_exist_and_can_be_spoken_of():
    with open(os.path.join(MOD, 'keys.json'), encoding='utf-8') as file:
        named = json.load(file)
    for commands in named.values():
        assert set(commands.values()) <= set(sentences.TEXTS['layer_keys'])
    assert set(named['in a list'].values()) <= set(keys.LIST_ACTS)
    assert set(MOVES) < set(named['on a screen'].values())


def test_the_key_with_which_windows_closes_a_window_is_left_alone(heard):
    seen, acted = [], []

    class Map:
        def process_key(self, _type, key, event):
            seen.append(key)

    keys.wrap(Map, BINDINGS, {'act': lambda key_map, event: acted.append(event)}, DOWN, lambda event: False,
              lambda event: event == 'with alt')
    Map().process_key(DOWN, OURS, 'with alt')
    Map().process_key(DOWN, OURS, 'without')
    assert seen == [OURS] and acted == ['without']
