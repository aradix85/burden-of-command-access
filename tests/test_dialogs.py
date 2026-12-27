"""What of a dialog is news, and walking and choosing in it, without a game. Which method sets which
part, and that a choice lands, is measured in the running game; see reports/haken.md."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import dialogs  # noqa: E402
import images  # noqa: E402
import speech  # noqa: E402


class Button:
    def __init__(self, text, does=None, enabled=True):
        self.text, self.mouse_over_txt, self.enabled, self.done = text, does, enabled, 0

    def get_txt(self):
        return self.text

    def enabled_p(self):
        return self.enabled

    def gen_disabled_txt(self):
        return 'DISABLED: %s' % self.mouse_over_txt

    def do_action(self):
        self.done += 1


class KeyMap:
    """The key map of a dialog, that keeps the keys the layer hands it."""
    def __init__(self):
        self.got = []
        self.key_mapping_lkup = {(13, False): 'submit'}

    def process_key(self, _type, key, event):
        self.got.append((key, event))


class Dialog:
    def __init__(self):
        self.key_map = KeyMap()

    def get_ControllerMapI(self):
        return self.key_map


@pytest.fixture
def heard(monkeypatch):
    fake = type(sys)('pygame')
    fake.KEYDOWN, fake.K_1, fake.K_RETURN = 'down', 49, 13
    monkeypatch.setitem(sys.modules, 'pygame', fake)
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    monkeypatch.setattr(dialogs, 'page', dialogs.Page(Dialog(), story=False))
    dialogs.showing.clear()
    dialogs.captions.clear()
    return recorder.spoken


def press(*commands):
    """As keys.py does it: the act, and then the game's part when it hands one back."""
    for command in commands:
        games_part = dialogs.page.do(command, 'event')
        if games_part:
            games_part()


def test_a_text_the_story_sets_again_is_spoken_once_and_a_new_one_is_heard(heard):
    for text in ('A whistle blows.', 'A whistle blows.', 'You move.', 'A whistle blows.'):
        dialogs._set('text', text)
    assert heard == ['A whistle blows.', 'You move.', 'A whistle blows.']


def test_a_title_and_a_text_that_read_the_same_are_two_things(heard):
    dialogs._set('title', 'Orders')
    dialogs._set('text', 'Orders')
    assert heard == ['Orders', 'Orders']


def test_a_portrait_that_comes_back_on_a_later_page_is_not_described_again(heard):
    for caption in ('Sergeant Grant', 'The umpire', 'Sergeant Grant', None):
        dialogs._caption(caption)
    assert heard == ['Sergeant Grant', 'The umpire']


@pytest.fixture
def reader(monkeypatch):
    """What waits to be read: (image, whom to tell)."""
    waiting = []
    monkeypatch.setattr(images, 'when_read', lambda image, tell: waiting.append((image, tell)))
    return waiting


def test_what_is_written_on_a_picture_joins_the_list_and_only_that_it_is_there_is_said(heard, reader):
    dialogs._set('text', 'Watch the hexes.')
    dialogs._picture('surface', 'hexes.png')
    dialogs._picture('the same picture anew', 'hexes.png')
    (image, tell), = reader
    dialogs.page.offer([Button('Go on'), Button('Go back')])
    press('last option')
    tell(['White is where you can move.', 'Lighter is what you see.'])
    assert heard == ['Watch the hexes.', 'Go back', 'text on the picture']
    assert dialogs.page.choice() == 2  # she stands where she stood
    press('first option', 'next option', 'next option', 'next option')
    assert heard[3:] == ['Watch the hexes.', 'White is where you can move.',
                         'Lighter is what you see.', 'Go on']
    press('choose')
    assert dialogs.page.buttons[0].done == 1


def test_a_picture_that_is_gone_or_has_no_text_is_not_mentioned(heard, reader):
    dialogs._picture('surface', 'first.png')
    dialogs._picture('surface', 'second.png')
    (_, first), (_, second) = reader
    first(['Too late.'])
    second([])
    assert heard == [] and dialogs.page.written == []
    assert ('Too late.',) in dialogs.manual.seen  # she went on before it was read: F4 has it


def test_a_label_the_game_loads_anew_for_the_same_picture_is_not_news(heard, reader):
    dialogs._picture('photo', 'photo.png')
    dialogs._caption(object())
    dialogs._picture('photo again', 'photo.png')
    dialogs._caption(object())
    for _, tell in reader[1:]:
        tell(['Fifth Army, Italy.'])
    assert heard == ['text on the picture'] and dialogs.page.written == ['Fifth Army, Italy.']


def test_a_picture_that_cannot_be_read_is_not_said_to_hold_text(heard, reader):
    dialogs._picture('photo', 'photo.png')
    reader[0][1](images.UNREADABLE)
    assert heard == []


def test_a_line_on_a_picture_that_looks_like_a_placeholder_is_heard(heard, reader):
    dialogs._picture('screen', 'screen.png')
    reader[0][1](['<Hold down the Alt key for help.>'])
    press('next option')
    assert heard[1:] == ['<Hold down the Alt key for help.>']


def test_the_typed_label_of_a_photograph_joins_the_list(heard, reader):
    dialogs._picture('photo', 'photo.png')
    dialogs._caption(label := object())
    dialogs._caption(label)
    (_, photo), (_, tell) = reader
    tell(['Fifth Army, Italy.'])
    photo([])
    assert heard == ['text on the picture'] and dialogs.page.written == ['Fifth Army, Italy.']


def test_what_the_game_marks_as_missing_is_not_spoken(heard):
    dialogs._set('title', '<TBD>')
    dialogs._set('text', ' ')
    dialogs._caption('<MISSING CAPTION FILE. Please report>')
    assert heard == []


def test_a_dialog_is_walked_from_its_text_to_its_choices_with_what_each_does(heard):
    dialogs._set('title', 'Confirm Move')
    dialogs._set('text', 'Are you sure?')
    dialogs.page.offer([Button('Just 1Squad', 'Leaving Lt. Wilson behind.'), Button('Cancel')])
    del heard[:]
    press('next option', 'next option', 'next option', 'previous option', 'first option', 'last option')
    assert heard == ['Just 1Squad. Leaving Lt. Wilson behind.', 'Cancel',
                     'Just 1Squad. Leaving Lt. Wilson behind.', 'Are you sure?', 'Cancel']


def test_a_dialog_without_a_text_starts_at_its_title_and_a_later_title_leaves_the_text(heard):
    dialogs._set('title', 'Confirm Move')
    press('first option')
    dialogs._set('text', 'Are you sure?')
    dialogs._set('title', 'Really?')
    press('first option')
    assert heard == ['Confirm Move', 'Confirm Move', 'Are you sure?', 'Really?', 'Are you sure?']


def test_enter_does_the_button_the_player_stands_on_and_a_disabled_one_is_read_again(heard):
    one, two = Button('One'), Button('Two', 'spent', enabled=False)
    dialogs.page.offer([one, two])
    press('next option', 'choose', 'next option', 'choose')
    assert (one.done, two.done) == (1, 0)
    assert heard == ['One', 'Two. DISABLED: spent', 'Two. DISABLED: spent']


def test_enter_in_a_story_goes_in_as_the_digit_of_that_choice(heard):
    dialogs.page.story = True
    here = dialogs.page.dialog.key_map
    assert dialogs.page.takes('choose')
    press('choose')  # nothing to choose from: the story waits for the player to go on
    dialogs.page.offer([Button('1. Go')])
    press('choose')  # one way to go
    dialogs.page.offer([Button('1. Go'), Button('2. Stay')])
    press('choose')  # two, and she stands on the text: she is told how
    assert heard[-1] == 'go down to your choice, and press enter there'
    press('next option', 'next option', 'choose')
    assert here.got == [(49, 'event'), (49, 'event'), (50, 'event')]


def test_enter_on_the_text_is_the_games_where_the_game_does_something_with_it(heard):
    here, elsewhere = dialogs.page.dialog.key_map, KeyMap()
    dialogs.page.offer([Button('Yes <y>')])
    assert not dialogs.page.takes('choose') and dialogs.page.takes('next option')
    press('next option')
    assert dialogs.page.takes('choose')
    assert dialogs.at(here) is dialogs.page and dialogs.at(elsewhere) is None


def test_enter_on_a_question_the_game_has_no_enter_for_says_how_to_answer(heard):
    dialogs.page.dialog.key_map.key_mapping_lkup = {(121, False): 'answer'}
    yes, no = Button('Yes <y>'), Button('No <n>')
    dialogs.page.offer([yes, no])
    assert dialogs.page.takes('choose')
    press('choose', 'next option', 'choose')
    assert heard == ['go down to your choice, and press enter there', 'Yes <y>'] and yes.done == 1


def test_a_new_text_takes_the_old_choices_away(heard):
    dialogs.page.offer([Button('One')])
    dialogs._set('text', 'Later.')
    press('last option')
    assert heard == ['Later.', 'Later.']


@pytest.fixture
def game(heard, monkeypatch):
    """Classes that call each other in the order the game's do, with the layer's hooks on them."""
    class ModalInterface(Dialog):
        def __init__(self, title='Quit?!', txt='Are you sure?'):
            super().__init__()
            self.title, self.txt, self.image_filename = title, txt, None

        def get_title_txt(self):
            return self.title

        def update_txt(self, nu_txt):
            pass

        def update_title(self, nu_title_txt):
            pass

        def die(self):
            pass

    class TextBox(ModalInterface):
        def update_caption(self, caption):
            pass

        def update_image(self, im, filename):
            pass

    class DialogBox(TextBox):
        def do_action(self, action_fn):  # the action first, then the dialog closes
            action_fn()
            self.die()

        def gen_and_prep_ChoicesColI(self):
            return Column()

    class Column:
        def get_WidgetIs(self):
            return [Button('Yes <y>'), Button('No <n>')]

    class Story(DialogBox):
        pass

    class GameCommand:
        def choose_choice(self, raw_choice_n):
            pass

    class ImageTextBox:
        def add_StoryPortraitI(self, image_filename, image, caption):
            pass

    package, modal, story = (type(sys)(name) for name in ('hex_game', 'modal', 'story'))
    package.modal_interface, package.story_ink = modal, story
    modal.ModalInterface, modal.TextBox, modal.DialogBox = ModalInterface, TextBox, DialogBox
    story.TextBoxCommandTextBox, story.GameCommand = Story, GameCommand
    story.ModalCommandImageTextBoxSprite = ImageTextBox
    monkeypatch.setitem(sys.modules, 'hex_game', package)
    monkeypatch.setattr(dialogs, 'last', None)
    dialogs.install()
    cut = []
    monkeypatch.setattr(speech, 'silence', lambda: cut.append(len(heard)))
    return package, cut


def test_a_dialog_opens_with_its_title_text_and_choices(game, heard):
    game[0].modal_interface.DialogBox().gen_and_prep_ChoicesColI()
    assert heard == ['Quit?!', 'Are you sure?', 'Yes <y>', 'No <n>']


def test_yes_or_no_by_the_games_own_key_stops_speech_before_what_it_leads_to(game, heard):
    dialog = game[0].modal_interface.DialogBox()
    dialog.do_action(lambda: speech.say('Canceled.'))
    assert heard[-1] == 'Canceled.' and game[1] == [len(heard) - 1]


def test_a_dialog_that_closes_stops_its_own_words_and_not_what_was_said_since(game, heard):
    game[0].modal_interface.ModalInterface().die()
    assert game[1] == [2]
    dialog = game[0].modal_interface.ModalInterface()
    speech.say('GE Squad: [Shoot!]')
    dialog.die()
    assert game[1] == [2]


def test_a_choice_in_the_story_stops_speech_and_takes_the_old_choices_away(game, heard):
    dialog = game[0].story_ink.TextBoxCommandTextBox()
    dialog.gen_and_prep_ChoicesColI()
    game[0].story_ink.GameCommand().choose_choice(1)
    assert game[1] and dialogs.page.buttons == []


def test_a_page_of_the_story_without_a_text_starts_at_its_title(game, heard):
    dialog = game[0].story_ink.TextBoxCommandTextBox(title='Machine Gun!')
    dialog.update_txt('First.')
    dialog.update_txt('')
    press('first option')
    assert heard[-1] == 'Machine Gun!'
