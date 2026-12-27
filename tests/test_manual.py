"""The field manual and what she has read, as lists: its subjects from a table like the game's, pages that join one
after the other as they are read, and the papers of this time, the last one first."""
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import images  # noqa: E402
import keys  # noqa: E402
import manual  # noqa: E402
import speech  # noqa: E402


@pytest.fixture
def heard(monkeypatch):
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    monkeypatch.setattr(keys, 'reading', None)
    monkeypatch.setattr(manual, 'seen', {})
    return recorder.spoken


@pytest.fixture
def reader(monkeypatch):
    """The recogniser in hand: reader(image, paragraphs) finishes a page."""
    waiting = {}
    monkeypatch.setattr(images, 'paragraphs', lambda image: None)
    monkeypatch.setattr(images, 'when_read', lambda image, tell: waiting.__setitem__(image, tell))
    return lambda image, paragraphs: waiting.pop(image)(paragraphs)


def act(name):
    keys.LIST_ACTS[name]('map', None)


def test_the_subjects_come_from_the_games_table_with_the_pages_that_are_there(tmp_path):
    (tmp_path / 'one.png').write_bytes(b'')
    table = tmp_path / 'entries.csv'
    table.write_text('How to Win - 2 pages,one,gone,,\n\nMorale,one,,\n', encoding='utf-8')
    one = str(tmp_path / 'one.png')
    assert manual.subjects(str(table)) == [('How to Win - 2 pages', [one]), ('Morale', [one])]


def test_the_table_is_found_in_a_library_with_brackets_in_its_name(tmp_path, monkeypatch):
    table = tmp_path / 'Games [SSD]' / 'hex_game' / 'gfx' / 'help' / 'bocopedia_entries.csv'
    table.parent.mkdir(parents=True)
    table.write_text('Morale,\n', encoding='utf-8')
    monkeypatch.setitem(sys.modules, 'game', types.SimpleNamespace(GAME=str(tmp_path / 'Games [SSD]')))
    assert manual.subjects() == [('Morale', [])]


def test_whoever_waits_at_a_page_that_is_being_read_hears_it_and_who_walks_elsewhere_does_not(heard, reader, monkeypatch):
    monkeypatch.setattr(manual, 'subjects', lambda: [('How to Win', ['1.png', '2.png', '3.png'])])
    monkeypatch.setattr(keys, 'shown', lambda lines: keys.reading.lines is lines)
    manual.open_at('map', None)
    act('pick')
    assert heard[1:] == ['being read, this takes a few seconds']
    reader('1.png', ['first', 'second'])
    assert heard[-1] == 'first'
    act('next')
    act('next')      # not the end yet: another page is being read
    assert heard[-2:] == ['second', 'being read, this takes a few seconds']
    act('previous')
    reader('2.png', [])
    assert heard[-1] == 'second'
    act('next')
    assert heard[-1] == 'a picture without text'
    act('next')
    reader('3.png', ['third'])
    assert heard[-1] == 'third' and keys.reading.lines[-1] == 'third'
    act('close')
    assert heard[-1] == 'How to Win'


def test_in_a_text_no_key_of_the_battlefield_works_so_that_space_does_not_end_the_round(heard, monkeypatch):
    class Battle:
        keys, first = 'on the battlefield', ('end round',)

    monkeypatch.setattr(keys, 'walked', lambda key_map: Battle)
    bindings = {'anywhere': {}, 'in a list': {}, 'on the battlefield': {(32, False): 'end round'}}
    monkeypatch.setattr(manual, 'subjects', lambda: [('How to Win', [])])
    manual.open_at('map', None)
    assert keys.command(32, False, bindings, 'map') is None and keys.reading
    keys.open_list(['a list of the battle'], 'map')
    assert keys.command(32, False, bindings, 'map') == 'end round'


def test_what_she_has_read_stands_behind_the_subjects_the_last_first_and_once(heard, monkeypatch):
    monkeypatch.setattr(manual, 'subjects', lambda: [('How to Win', [])])
    letter = ['Dear John, ' + 'word ' * 20, 'Yours']
    for paragraphs in (letter, ['A map'], letter, [], images.UNREADABLE):
        manual.remember(paragraphs)
    manual.open_at('map', None)
    assert keys.reading.lines == [
        'How to Win', 'read before: Dear John, word word word word word word word word word word...', 'read before: A map']
    act('next')
    act('pick')
    assert keys.reading.lines == letter
