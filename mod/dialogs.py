"""Speak every dialog the game opens: its title and what it holds when it opens, and what the story
puts into it afterwards. reports\\haken.md, `The hook per text carrier`, says where each text lives.

The root's constructor and its two update methods cover every dialog class; tools\\chokepoints.py
checks that after every game update. A story dialog opens carrying the placeholder 'TBD' and gets
its real text straight afterwards through update_txt, so its text is never read off the dialog when
it opens. Every other dialog gets its text in its constructor and never calls update_txt.

The choices, the story's and those of the game's own dialogs, are buttons and all made in one method.
They are spoken as they stand on the screen. **An open dialog is also a list**: its text, or its
title when it has none, then a line per choice. The arrows walk it and Enter chooses; keys.py asks
`at` for the list and `takes` whether a key is for it, and every other key, the digits among them,
stays the game's. A dialog that is not a text with choices is a screen like any other: screens.py.
On a line stands what the game shows only on pointing with the mouse: what the choice does.

A choice made stops what is still being spoken: whoever has chosen need not hear the other choices
out. So does a dialog that closes, unless something else was said since, such as what the choice led
to. No other key stops speech, but Ctrl.

The captions are shown on pointing too and are spoken all the same: they say what the picture is or
who speaks. The history text is the game's own read-back and is not spoken.

One in five pictures of the stories has a text on it, and for a rule of the game or a report that is
often the only place. A caption can be a picture too, the typed label of an old photograph among its
stamps and scribbles. What images.py reads there stands in the list after the text; that it is there
is said in a few words.

The story often sets a title or a text that is already there, and puts the same portrait beside page
after page: what a dialog shows already is not news, and a caption is spoken once per dialog.
"""
import images
import manual
import news
import sentences
import speech
from hook import after, before
from reading import MOVES, NOT_OURS, Reading

PLACEHOLDER = '<'  # '<TBD>', '<MISSING CAPTION FILE...>': how the game marks a text that is not there
showing = {}      # 'title', 'text' and 'picture' of the open dialog; the game never has two open
captions = set()  # the captions spoken in it
page = None       # the open dialog as a list, or None
last = None       # what this module said last


class Page:
    """The open dialog as the list the player walks. The first line is its text, then what is written
    on its picture, then its choices."""
    keys = 'on a screen'

    def __init__(self, dialog, story):
        self.dialog, self.story = dialog, story
        self.written = []
        self.show('')

    def _list(self, at=0):
        self.reading = Reading([self.text, *self.written, *map(_line, self.buttons)])
        self.reading.at = at

    def show(self, text):
        """A new text: whatever could be chosen under the one before is gone."""
        self.text, self.buttons = text, []
        self._list()

    def offer(self, buttons):
        self.buttons = buttons
        self._list()

    def depict(self, written):
        """What is written on the picture now. She stays where she is, on the text or on a choice."""
        choice, self.written = self.choice(), written
        self._list(len(written) + choice if choice else min(self.reading.at, len(written)))

    def choice(self):
        """The number of the choice she stands on, 0 when that is none."""
        return max(self.reading.at - len(self.written), 0)

    def takes(self, command):
        """Whether this command of the layer works here now. Enter on the text of a dialog of the
        game's own is the game's where it does something with it: close the dialog, or confirm a field."""
        return command in MOVES or command == 'choose' and (
            self.choice() > 0 or self.story or bool(self.buttons) and not self._enter_is_the_games())

    def _enter_is_the_games(self):
        import pygame
        return any(key == pygame.K_RETURN for key, _released in self.dialog.get_ControllerMapI().key_mapping_lkup)

    def leaves(self, command):
        """A key of the list that does nothing here is the game's."""
        return True

    def others(self):
        """What every other key gives: the digits, y and n are the game's."""
        return NOT_OURS

    def do(self, command, event):
        """Walk, or choose. A choice comes back as the game's part, for keys.py to run: a fault in
        there is the game's own."""
        if command in MOVES:
            return _say(self.reading.move(command), speech.REPLACE)
        if self.choice() == 0 and len(self.buttons) > 1:
            # On the text. Not the first one straight away: who presses Enter through a story would choose unheard.
            return _say(sentences.TEXTS['walk_to_choice'], speech.REPLACE)
        choice = self.choice() or 1
        if self.story:
            import pygame
            # As its digit does: the game itself guards films, haste and the end of a story.
            digit = pygame.K_1 + choice - 1
            return lambda: self.dialog.get_ControllerMapI().process_key(pygame.KEYDOWN, digit, event)
        if self.buttons[choice - 1].enabled_p():
            speech.silence()
            return self.buttons[choice - 1].do_action
        return _say(self.reading.line(), speech.REPLACE)


def _line(button):
    """A choice with what the game says on pointing at it: what it does, or that it is disabled."""
    return sentences.titled(button.get_txt(), button.mouse_over_txt if button.enabled_p()
                            else button.gen_disabled_txt())


def _say(text, mode=speech.QUEUE):
    global last
    if isinstance(text, str) and text.strip():
        last = speech.wording(text)
        speech.say(text, mode)


def _there(text):
    """A text of the game, or '' for what only marks its place."""
    return text if isinstance(text, str) and not text.startswith(PLACEHOLDER) else ''


def _set(part, text):
    text = _there(text)
    if text != showing.get(part):
        showing[part] = text
        _say(text)
        if page and (part == 'text' or not showing.get('text')):
            page.show(text or showing.get('title') or '')


def _caption(caption):
    if not caption or caption in captions:
        return
    captions.add(caption)
    if isinstance(caption, str):
        _say(_there(caption))
    else:  # a photograph of its typed label
        _read(caption)


def _picture(image, name):
    """The dialog shows this picture now; what was written on the one before is gone."""
    if page and image and showing.get('picture') != (name or image):
        showing['picture'] = name or image
        page.depict([])
        _read(image)


def _read(image):
    """Most pictures are photographs without a word. What is written on the others joins the list,
    and only that it is there is said. The game loads a caption anew every time it shows it, so what
    stands in the list already is not news."""
    if not page:
        return
    then = page, showing.get('picture')

    def show(paragraphs):
        manual.remember(paragraphs)  # also when she has gone on meanwhile
        if paragraphs is images.UNREADABLE or then != (page, showing.get('picture')):
            return
        news = [paragraph for paragraph in paragraphs if paragraph not in page.written]
        if news:
            page.depict(page.written + news)
            _say(sentences.TEXTS['text_on_picture'])

    images.when_read(image, show)


def at(key_map):
    """The open dialog as a list, for a key that arrived at this key map, or None."""
    return page if page is not None and page.dialog.get_ControllerMapI() is key_map else None


def install():
    from hex_game import modal_interface, story_ink
    story_dialog = story_ink.TextBoxCommandTextBox

    def opened(dialog, _result, *args, **kwargs):
        global page
        news.flush()  # what happened before it
        showing.clear()
        captions.clear()
        story = isinstance(dialog, story_dialog)
        page = Page(dialog, story) if isinstance(dialog, modal_interface.TextBox) else None
        _set('title', dialog.get_title_txt())
        _picture(getattr(dialog, 'raw_image', None), dialog.image_filename)
        _caption(getattr(dialog, 'raw_caption', None))
        if not story:
            _set('text', getattr(dialog, 'txt', None))

    def closing(dialog):
        global page
        if page is not None and page.dialog is dialog:
            page = None
        if speech.history and speech.history[-1] == last:
            speech.silence()

    def chosen(command, _result, raw_choice_n):
        speech.silence()
        if page:
            page.show(page.text)  # what follows need not set another text

    def choices(dialog, column):
        page.offer(column.get_WidgetIs())
        for button in page.buttons:
            _say(button.get_txt() if button.enabled_p() else _line(button))

    after(modal_interface.ModalInterface, '__init__', opened)
    before(modal_interface.ModalInterface, 'die', closing)
    # Yes, no and confirm, by button and by key: what they do speaks before the dialog closes.
    before(modal_interface.DialogBox, 'do_action', lambda dialog, action_fn: speech.silence())
    after(modal_interface.ModalInterface, 'update_txt', lambda dialog, _, nu_txt: _set('text', nu_txt))
    after(modal_interface.ModalInterface, 'update_title',
          lambda dialog, _, nu_title_txt: _set('title', nu_title_txt))
    after(modal_interface.TextBox, 'update_caption', lambda dialog, _, caption: _caption(caption))
    after(modal_interface.TextBox, 'update_image', lambda dialog, _, im, filename: _picture(im, filename))
    after(story_ink.ModalCommandImageTextBoxSprite, 'add_StoryPortraitI',
          lambda sprite, _, image_filename, image, caption: _caption(caption))
    after(modal_interface.DialogBox, 'gen_and_prep_ChoicesColI', choices)
    # The root's part of making a choice; what follows from it is only shown after this.
    after(story_ink.GameCommand, 'choose_choice', chosen)
