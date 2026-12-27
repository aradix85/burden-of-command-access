"""Where the player stands on a screen and which keys it takes, without a game. What the lines of a
screen are is the game's answer, measured in the running game; see reports/haken.md."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import images  # noqa: E402
import pictures  # noqa: E402
import screens  # noqa: E402
import speech  # noqa: E402


class Sprite:
    def __init__(self, disabled=False):
        self.disabled = disabled

    def disabled_p(self):
        return self.disabled

    def selected_p(self):
        return False


class Line:
    """A line with the answers items.Item gives."""
    covers = ours = False

    def __init__(self, name, clickable=True, disabled=False, kind=Sprite):
        self.words, self.can, self.clicked = name, clickable, 0
        self.control = self.key = kind(disabled)
        self.sprites = [self.control]

    def brief(self):
        return self.words

    line = brief

    def clickable(self):
        return self.can

    def picks(self):
        return False

    opens = slides = picks

    def click(self, right=False):
        self.clicked += 1


class CancelButton(Sprite):
    """Named after one that screens.json says leads back."""


@pytest.fixture
def heard(monkeypatch):
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    for nothing in ('_acts_on_row', '_typed_in'):  # each asks for a class of the game
        monkeypatch.setattr(screens, nothing, lambda sprite: None)
    monkeypatch.setattr(screens, '_typing', None)
    monkeypatch.setattr(screens, 'on_map', False)
    monkeypatch.setattr(screens, '_awaited', set())
    screens.at_line.clear()
    return recorder.spoken


def press(screen, command):
    games_part = screen.do(command, 'event')
    if games_part:
        games_part()


def test_a_screen_finds_the_line_again_and_the_nearest_when_that_line_is_gone(heard):
    lines = [Line('one'), Line('two'), Line('three')]
    press(screens.Screen('menu', lines), 'last option')
    assert screens.Screen('menu', lines).item().words == 'three'
    assert screens.Screen('menu', lines[:2]).item().words == 'two'
    assert screens.Screen('another menu', lines).item().words == 'one'


def test_enter_clicks_and_a_disabled_button_only_says_its_line_again(heard):
    lines = [Line('Saves'), Line('Continue. DISABLED: nothing saved', disabled=True)]
    screen = screens.Screen('menu', lines)
    press(screen, 'choose')
    press(screen, 'next option')
    press(screen, 'choose')
    assert [line.clicked for line in lines] == [1, 0]
    assert heard == ['Continue. DISABLED: nothing saved'] * 2


def test_escape_says_and_clicks_the_button_that_leads_back(heard):
    lines = [Line('Sound'), Line('Cancel. Without saving!', kind=CancelButton)]
    screen = screens.Screen('settings', lines)
    assert screen.takes('back')
    press(screen, 'back')
    assert lines[1].clicked == 1 and heard == ['Cancel. Without saving!']


def test_a_screen_keeps_every_key_while_something_can_be_clicked(heard):
    screen = screens.Screen('report', [Line('Lt. Wilson', clickable=False), Line('Go on')])
    assert screen.others() is None and not screen.takes('choose')
    assert not any(screen.leaves(command) for command in ('choose', 'back', 'less', 'more'))


def test_where_nothing_can_be_clicked_enter_and_escape_are_the_games_and_close_it(heard):
    screen = screens.Screen('outcome', [Line('The Men: Draw', clickable=False)])
    assert screen.leaves('choose') and screen.leaves('back') and not screen.leaves('less')


def test_while_typing_the_other_keys_go_to_the_field_until_she_walks_on(heard, monkeypatch):
    class Field:
        typed = []

        def process_keydown(self, key, event):
            self.typed.append(key)

    class Event:
        key = 'a digit'

    screen = screens.Screen('settings', [Line('Delay, 250'), Line('Done')])
    monkeypatch.setattr(screens, '_typing', (Field(), '250'))
    assert screen.others() == 'type' and not screen.takes('less') and not screen.leaves('less')
    screens.typed('key map', Event)
    assert Field.typed == ['a digit']
    press(screen, 'next option')
    assert screen.others() is None


@pytest.fixture
def page(heard, monkeypatch):
    """A screen with a subject, and a page that is read when page['read'] is filled."""
    page, waiting = {'image': 'one.png', 'read': None}, []
    sprite = Sprite()

    def current():
        return screens.Screen('manual', [subject, *pictures.lines(sprite, page['image'], covers=False)])

    subject = Line('Unit types')
    monkeypatch.setattr(pictures.Picture, 'picks', lambda item: False)  # asks for a class of the game
    monkeypatch.setattr(images, 'paragraphs', lambda image: page['read'])
    monkeypatch.setattr(images, 'when_read', lambda image, tell: waiting.append(tell))
    monkeypatch.setattr(screens, 'current', current)
    page['subject'], page['waiting'] = subject, waiting
    return page


def test_a_click_that_brings_another_page_goes_to_it_and_it_speaks_once_it_is_read(page, heard):
    screens._say_what_changed(page['subject'], 'Unit types', 'another.png', screens.current())
    assert heard == ['a picture']
    page['read'] = ['Rifle Squad', 'One order to move.']
    for tell in page['waiting']:
        tell(page['read'])
    assert heard == ['a picture', 'Rifle Squad']
    screens.current().do('next option', None)
    assert heard[2:] == ['One order to move.']


def test_a_page_that_is_read_while_she_is_elsewhere_stays_silent(page, heard):
    screens._say_what_changed(page['subject'], 'Unit types', 'another.png', screens.current())
    screens.current().do('previous option', None)
    page['read'] = ['Rifle Squad']
    for tell in page['waiting']:
        tell(page['read'])
    assert heard == ['a picture', 'Unit types']


def test_enter_on_the_subject_whose_page_is_open_goes_to_that_page(page, heard):
    page['read'] = ['Rifle Squad']
    screens._say_what_changed(page['subject'], 'Unit types', 'one.png', screens.current())
    assert heard == ['Rifle Squad']


def test_walking_while_a_page_is_read_does_not_make_it_speak_more_than_once(page, heard):
    screens._say_what_changed(page['subject'], 'Unit types', 'another.png', screens.current())
    for command in ('first option', 'last option', 'last option'):
        screens.current().do(command, None)
    page['read'] = ['Rifle Squad']
    for tell in page['waiting']:
        tell(page['read'])
    assert heard.count('Rifle Squad') == 1


class Letter:
    """A view that covers the screen, on one that has buttons."""


@pytest.fixture
def shown(heard, monkeypatch):
    """What tick sees: shown[0] is the picture in front, or None for the screen under it."""
    shown, buttons = [None], [Line('Paper 1'), Line('Paper 2'), Line('Go on')]
    sprite = Sprite()

    class Interface:
        def get_ModalI(self):
            return shown[0]  # stands for the view that comes and goes

    monkeypatch.setattr(pictures.Picture, 'picks', lambda item: False)
    monkeypatch.setattr(images, 'paragraphs', lambda image: [image + ', ' + word for word in ('top', 'foot')])
    monkeypatch.setattr(screens, '_interface', Interface)
    monkeypatch.setattr(screens, '_views', lambda interface: [Letter] if shown[0] else [])
    monkeypatch.setattr(screens, '_on_battlefield', lambda views: False)
    monkeypatch.setattr(screens, '_in_order',
                        lambda views: pictures.lines(sprite, shown[0]) if views else buttons)
    monkeypatch.setitem(sys.modules, 'hex_game', package := type(sys)('hex_game'))
    package.modal_interface = type(sys)('modal_interface')
    package.modal_interface.TextBox = Letter
    monkeypatch.setattr(screens, '_seen', None)
    monkeypatch.setattr(screens, '_said', None)
    return shown


def test_every_letter_opens_at_its_top_and_under_it_she_finds_her_line(shown, heard):
    def frames(front):
        shown[0] = front
        screens.tick()
        screens.tick()

    frames(None)
    screens.current().do('next option', None)
    frames('one')
    screens.current().do('last option', None)
    frames('two')
    frames(None)
    assert heard == ['Paper 1', 'Paper 2', 'one, top', 'one, foot', 'two, top', 'Paper 2']


class TopicNavNextButton(Sprite):
    """Named after the one screens.json says turns to the next page."""


class ManualNextButton(TopicNavNextButton):
    """The field manual has one of its own."""


def test_page_down_clicks_the_button_of_the_next_page_from_any_line_and_is_silent_on_the_last(heard):
    lines = [Line('Unit types'), Line('One order to move.', clickable=False), Line('Next', kind=ManualNextButton)]
    screen = screens.Screen('manual', lines)
    press(screen, 'next option')
    assert screen.takes('next page') and not screen.takes('previous page')
    press(screen, 'next page')
    assert [line.clicked for line in lines] == [0, 0, 1] and heard == ['One order to move.']
    last = screens.Screen('manual', lines[:2])
    assert not last.takes('next page') and not last.leaves('next page')


def test_a_photograph_without_a_word_says_so(page):
    page['read'] = []
    assert [item.line() for item in screens.current().items] == ['Unit types', 'a picture without text']
