"""Every screen beside the battlefield as a list: menus, lists of saves, settings, the end of a
scenario. reports\\haken.md, `Screens as lists`, says what the game was asked and what it answered.

The game itself knows what can be clicked now, on each view and on the display. That answer is the
list, in reading order; nothing is kept but where the player stands. The arrows walk it, Enter clicks,
Escape clicks the button that leads back, left and right change a value, Page Up and Page Down click the
buttons that turn a page. A line says what the game
says on pointing: the name, the state, the explanation. When a screen opens or closes only the line
the player then stands on is spoken, without its explanation.

**While a screen is a list every key is the layer's**, also one that does nothing there: under a menu
the game still gives its own keys a meaning, and any key closes the report at the end of a scenario.
Only what is typed goes on, to the text field she is in, and Enter and Escape where nothing can be
clicked.

screens.json holds what the game does not say itself: names for buttons without a word, what is left
out, texts that belong to the list although they cannot be clicked, which buttons lead back and which
turn a page.

A picture with text on it is lines of the list too, one per paragraph; see pictures.py. A click that
brings another picture puts the player on its first line. Reading it takes a moment: until then the
line only says that it is a picture, and it speaks by itself when she still stands there.

The battlefield's own buttons are the same question to the display alone, behind a key.
"""
import weakref

import images
import manual
import pictures
import sentences
import speech
from hook import after
from items import KNOWN, Item, corner, text_on
from reading import MOVES, Reading

HIDDEN, BACK, TEXTS = set(KNOWN['hidden']), set(KNOWN['back']), set(KNOWN['texts'])
PAGES = KNOWN['pages']  # command: the button that turns the page

at_line = {}         # screen: (line, its number) where the player stood: she finds it back
on_map = False       # the list of the battlefield's buttons is open
_seen = _said = None  # the screen as it was one frame ago, and the one last spoken
_changed = None      # (item, what it said, the picture on the screen) after a click: spoken again
#                      when it says something else
_typing = None       # (field, what stood in it) once Enter has put the cursor there
_awaited = set()     # the pictures that speak by themselves once they have been read


def _interface():
    from hex_game.util.gt_debug_utils import get_GEI_early
    engine = get_GEI_early()
    interface = engine and engine.get_InterfaceI()
    return interface and interface.get_GDI() and interface


def _items(pad):
    """The lines of one view, from top to bottom and from left to right."""
    from hex_game import (aid_view, character_sheet, forms, scrollable_image_view, scrollable_pick_lists,
                          topics_view, vc_modal)
    if isinstance(pad, aid_view.AidView):
        import aid
        return pictures.help_sheet(pad) or aid.items(pad)
    if isinstance(pad, vc_modal.OOAView):
        import aid
        return aid.out_of_action(pad)
    if isinstance(pad, character_sheet.CharacterSheetView):
        import sheet
        return sheet.items(pad)
    if isinstance(pad, scrollable_image_view.ScrollableImageView):
        return pictures.paper(pad)
    rows = {}
    for sprite in _sprites(pad):
        row = sprite.get_PackagerI()
        together = isinstance(row, (forms.LabeledInputRow, scrollable_pick_lists.PickListMultiLabelChoiceWidget))
        rows.setdefault(id(row) if together else id(sprite), (row if together else None, []))[1].append(sprite)
    items = []
    for row, sprites in rows.values():
        sprites.sort(key=lambda sprite: sprite.calc_SurfaceI_group_draw_rect().x)
        if isinstance(row, forms.LabeledInputRow) and row.get_InputWidgetI():
            items.append(Item([row.get_LabelSpriteI()], row.get_InputWidgetI()))
        else:
            items.append(Item(sprites))
    items = sorted((item for item in items if item.name() or item.value() or item.help()), key=corner)
    return pictures.with_page(pad, items) if isinstance(pad, topics_view.TopicsView) else items


def _sprites(pad):
    """What can be clicked, and the texts that cannot but say what the screen is about. On a view
    where nothing can be clicked, such as the outcome of a scenario, every text."""
    from hex_game import messagesprite
    clickable = pad.get_candidate_moused_over_SpriteIs(None)
    texts = [sprite for sprite in pad.get_active_SpriteIs()
             if isinstance(sprite, messagesprite.MessageSprite) and sprite.draw_f and sprite not in clickable
             and len(text_on(sprite) or '') > 2
             and (not clickable or TEXTS & _kinds(sprite))]
    return [sprite for sprite in clickable + texts if type(sprite).__name__ not in HIDDEN]


def _kinds(sprite):
    """The names of its class and of those that one is made from: the field manual has a kind of its own
    of every button of a list of subjects."""
    return {base.__name__ for base in type(sprite).__mro__}


class Screen:
    keys = 'on a screen'

    def __init__(self, which, items):
        self.which, self.items = which, items
        row = next((item for item in items if item.picks() and item.control.selected_p()), None)
        for item in items:
            if row and _acts_on_row(item.control):
                item.acts_on = row.name()
        key, number = at_line.get(which, (None, 0))
        self.reading = Reading(items)
        self.reading.at = next((i for i, item in enumerate(items) if item.key == key),
                               min(number, len(items) - 1))

    def item(self):
        return self.reading.line()

    def picture(self):
        """The first line of the picture on it, or None."""
        return next((item for item in self.items if isinstance(item, pictures.Picture)), None)

    def stand(self, item):
        self.reading.at = self.items.index(item)
        at_line[self.which] = item.key, self.reading.at

    def back(self):
        return next((item for item in self.items if type(item.sprites[0]).__name__ in BACK
                     or item.covers), None)

    def turns(self, command):
        """The button for the next or the previous page, None on the last or the first one: the game
        takes it away there."""
        return next((item for item in self.items if PAGES[command] in _kinds(item.sprites[0])), None)

    def takes(self, command):
        """Whether this command of the layer does something on the line where she stands."""
        if command in ('less', 'more'):
            return self.item().slides() or command == 'more' and self.item().opens()
        if command == 'back':
            return on_map or self.back() is not None
        if command in PAGES:
            return self.turns(command) is not None
        return command in MOVES or self.item().clickable()

    def leaves(self, command):
        """Whether a key of the list is the game's after all: what closes a screen on which nothing
        can be clicked."""
        return command in ('choose', 'back') and not any(item.clickable() for item in self.items)

    def others(self):
        """What every other key gives: nothing, or what it types while the cursor is in a field."""
        return 'type' if _typing else None

    def do(self, command, event):
        """Walk, or hand back the click for keys.py to run: a fault in there is the game's own."""
        global on_map, _typing
        if command in MOVES:
            _typing = None
            item = self.reading.move(command)
            if item:
                self.stand(item)
                _say(item, item.line(), speech.REPLACE)
            return None
        item = self.turns(command) if command in PAGES else self.item()
        if command == 'back':
            if on_map:
                on_map = False
                return speech.say(sentences.TEXTS['list_closed'], speech.REPLACE)
            item = self.back()
            if item.covers:
                speech.silence()
                self._remember(item)
            else:
                speech.say(item.line(), speech.REPLACE)  # what it leaves behind: unsaved changes
            return item.click
        if command == 'more' and item.opens():
            return lambda: item.click(right=True)
        if command in ('less', 'more'):
            self._remember(item)
            return lambda: item.slide(1 if command == 'more' else -1)
        if item.ours:
            return item.open()
        if not item.covers and item.control.disabled_p():
            return speech.say(item.line(), speech.REPLACE)
        speech.silence()
        on_map = False
        self._remember(item)
        _typing = _typed_in(item.control)
        if item.picks() and item.control.selected_p():
            return None  # clicking it again would take the choice back; tick goes on to the button
        return item.click

    def _remember(self, item):
        """How it is before the click, for tick."""
        global _changed
        picture = self.picture()
        _changed = item, item.brief(), picture and picture.image


def _say(item, text, mode=speech.QUEUE):
    """A line of a screen. One of a picture that is still being read speaks again once it is, when
    she then still stands on it."""
    speech.say(text, mode)
    if isinstance(item, pictures.Picture) and item.unread() and item.image not in _awaited:
        _awaited.add(item.image)
        images.when_read(item.image, lambda _paragraphs: _was_read(item))


def _was_read(item):
    _awaited.discard(item.image)
    if item.covers:  # a letter or a paper
        manual.remember(images.paragraphs(item.image))
    screen = current()
    if screen and screen.item().key == item.key:
        speech.say(screen.item().line())


def _acts_on_row(sprite):
    from hex_game import main_menu_view
    return isinstance(sprite, (main_menu_view.MainMenuLoadPickListFileButton,
                               main_menu_view.MainMenuDeleteSaveGamePickListFileButton))


def _typed_in(sprite):
    from hex_game import widgets
    return (sprite, sprite.get_final_user_txt()) if isinstance(sprite, widgets.TextInputField) else None


def typed(key_map, event):
    """A key for the text field she is in. The layer hands it over itself: the key map of the screen
    between two scenarios knows no text fields."""
    _typing[0].process_keydown(event.key, event)


def _views(interface):
    return sorted(interface.get_GDI().get_ViewIs(), key=lambda view: -view.layer_n)


def _on_battlefield(views):
    from hex_game import mapview
    return any(isinstance(view, mapview.MapView) for view in views)


def current():
    """The screen that is open now, or None: on the battlefield, and while a dialog with a text is
    open, that one is the list."""
    from hex_game import modal_interface
    interface = _interface()
    if not interface or isinstance(interface.get_ModalI(), modal_interface.TextBox):
        return None
    views = _views(interface)
    if _on_battlefield(views):
        items = _battlefield_buttons(interface.get_GDI()) if on_map else []
        return Screen('battlefield', items) if items else None
    items = _in_order(views)
    # What covers a screen is a screen of its own: under it she finds the line she left. So is a sheet
    # that is being edited, which the game calls its mode, and the same sheet of another man.
    return Screen((items[0].covers, *((weakref.ref(view), getattr(view, 'mode', None)) for view in views)),
                  items) if items else None


def _battlefield_buttons(display):
    from hex_game import widgets
    return sorted((Item([sprite]) for sprite in display.get_candidate_moused_over_SpriteIs(None)
                   if isinstance(sprite, widgets.ButtonMixIn) or type(sprite).__name__ in TEXTS), key=corner)


def _in_order(views):
    """What lies on top of a view goes where it lies: after what stands above it there, before the
    rest. So a list comes between its heading and its buttons. A picture hides what is under it."""
    items = []
    for view in reversed(views):
        mine = _items(view)
        if mine and mine[0].covers:
            items = []
        top = view.get_OnScrnI_draw_rect().y
        above = [item for item in items if item.bottom <= top]
        for item in mine:
            item.bottom = top if item.covers \
                else top + item.sprites[0].calc_SurfaceI_group_draw_rect().bottom
        items = above + mine + [item for item in items if item not in above]
    return items


def at(key_map):
    """The open screen, for keys.py. Every key arrives at the key map of what is in front."""
    return current()


def open_on_map(key_map, event):
    """The battlefield's buttons as a list, until one is chosen or Escape closes it."""
    global on_map
    if not _on_battlefield(_views(_interface())):
        return
    on_map = True
    at_line.pop('battlefield', None)  # a list that is opened starts at the top
    speech.say(current().item().line(), speech.REPLACE)


def tick():
    """Once per frame: say where the player stands when another screen has come in front, and what a
    click changed. A screen is built in steps, so it is spoken when it was the same a frame ago."""
    global _seen, _said, _changed, _typing, on_map
    interface = _interface()
    now = interface and (interface.get_ModalI(), *_views(interface))
    if not now:
        return
    if now != _seen:
        _seen = now
    elif now != _said:
        _said, _changed, _typing, on_map = now, None, None, False
        screen = current()
        if screen:
            if screen.items[0].covers:  # every letter starts at its top
                screen.stand(screen.items[0])
            _say(screen.item(), screen.item().brief())
    elif _changed:
        (item, before, picture), _changed = _changed, None
        _say_what_changed(item, before, picture, current())
    elif _typing and _typing[0].get_final_user_txt() != _typing[1]:
        _typing = _typed_in(_typing[0])
        if str(_typing[1]).strip():
            speech.say(str(_typing[1]), speech.REPLACE)


def _say_what_changed(item, before, picture, screen):
    """After a click that left the same screen open. When it brought another picture, or was on the
    subject whose page is open already, she stands on that. A row is only chosen by it: she then
    stands on the button that starts or loads it."""
    act = next((other for other in screen.items if _acts_on_row(other.control)
                and not _deletes(other.control)), None) if screen else None
    shown = screen and screen.picture()
    if shown and (shown.image != picture or item.brief() == before):
        screen.stand(shown)
        _say(shown, shown.line())
    elif item.picks() and act:
        screen.stand(act)
        speech.say(act.line())
    elif item.control.alive_p() and item.control.draw_f:
        if item.brief() != before:
            speech.say(item.brief(), speech.REPLACE)
    elif screen:  # the button went with what it did: say where she stands now
        speech.say(screen.item().brief())


def _deletes(sprite):
    from hex_game import main_menu_view
    return isinstance(sprite, main_menu_view.MainMenuDeleteSaveGamePickListFileButton)


def install():
    from hex_game import eventmanager
    after(eventmanager.EventManager, 'consume_event_queue', lambda manager, _result: tick())
