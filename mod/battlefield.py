"""The battlefield as the player walks it: a cursor over the hexes, lists of places, and a key that acts
on the place she is at. reports\\slagveld.md is the design.

**The cursor is the game's own mouse.** Every step points it at the hex, so the game itself works out
what a sighted player gets to see there: the path, the combat screen, why something cannot be done. Enter
is a click: the left one on her own unit, which selects it, and the right one anywhere else, which walks,
fires or gives the order that is active. The game reads ctrl itself: with it a click sets a waypoint.
A hex that is too far for one move gives the places on the way there where the units can stop now.
An order becomes active by the game's own key for it or from the list; the game shows that by the mouse,
so the layer says it.

Comma and period walk the places of one kind, with shift the kinds; places.py makes them. The place she
chooses there is where the cursor then stands.

What takes more than a line is a list of its own that keys.py opens: the arrows walk it, Escape closes
it. While a dialog or a menu is open none of this works; dialogs.py and screens.py come first.
"""
import weakref

import choices
import ground
import items
import news
import places
import sentences
import speech
import units
from hook import after, before
from reading import NOT_OURS

TEXTS = sentences.TEXTS
STEPS = {'north': (0, -1), 'south': (0, 1), 'west': (-1, 0), 'east': (1, 0)}


class Battlefield:
    """One battle: where the cursor is, and where she is in the lists."""
    keys = 'on the battlefield'
    first = 'act', 'field', 'end round'  # the keys F1 names before all others; they work in a list too

    def __init__(self, game_map):
        self.map = weakref.ref(game_map)
        self.lists = places.Places()
        self.hex, self.unit = ground.anchor(), None  # the unit of the list line she chose, if any
        self.foe = None      # the enemy she is playing her units against: Enter goes on with him
        self.walking = False  # she has moved the cursor herself: Enter is then for that hex
        self.order = None    # the order that is active, by the game's name for it
        self.armed_by = 0    # the key press that made it active
        self.asked = 0       # the last key press that arrived here, not at a dialog
        self.giving = False  # she is giving it now: that it then ends is no news
        self.selected = []   # who was selected before the key that the game's own cancel answers

    def takes(self, command):
        return True

    def leaves(self, command):
        return False

    def others(self):
        """The orders, the end of the round, saving: every other key is the game's."""
        return NOT_OURS

    def do(self, command, event):
        if command in STEPS:
            return self._go(*STEPS[command])
        return getattr(self, '_' + command.replace(' ', '_'))()

    def _go(self, columns, rows):
        column, row = self.hex.get_map_xy()
        there = self.map().get_HSI(column + columns, row + rows)
        if there:
            self._stand(there, walking=True)
            speech.say(ground.line(there), speech.REPLACE)
            self._point()

    def _stand(self, there, unit=None, walking=False):
        self.hex, self.unit, self.walking = there, unit, walking
        if walking:
            self.foe = None

    def _to_unit(self):
        self._stand(ground.anchor())
        speech.say(ground.line(self.hex), speech.REPLACE)
        self._point()

    # The mouse

    def _spot(self):
        """A point on this hex: its middle, or its top where a hill in front of it covers the middle."""
        rect = self.hex.get_RefI_draw_rect()
        spots = rect.center, (rect.centerx, rect.top + rect.height // 8)
        return next((spot for spot in spots if self.map().get_HSI_from_OffScrnI_xy(spot, True) is self.hex),
                    rect.center)

    def _point(self):
        """Over an enemy the game puts up the combat screen, and as long as that is there it takes the
        orders away and shows no card. So it goes again; _attack asks for it."""
        self.map().process_mouse_over(self._spot())
        if self.map().get_HUDI():
            self._away()

    def _away(self):
        """The mouse off everything, so that pointing at the same place is new to the game."""
        if self.map().moused_over_SpriteI:
            self.map().moused_over_SpriteI.cleanup_after_mouse_over()
        self.map().update_moused_over_HSI(None)
        self.map().update_moused_over_SpriteI(None)

    def _click(self, button, on):
        from hex_game import event
        place = self.map().OffScrnI_xy_to_DisplayScrnI_xy(self._spot())
        for way in ('Down', 'Up'):
            name = 'Mouse%sButton%sEve' % (button, way)
            getattr(on, 'process_%sI' % name)(getattr(event, name + 'nt')(place))

    # Acting

    def _act(self):
        """Where she walked the cursor to, that place; else the enemy she is playing against, what her unit
        can do, or without either the whole battle."""
        if not self.walking:
            if self.map().any_selected_special_action_p():
                return None if self._busy() else self._aim()
            if self.foe in places.enemies():
                return self.take_on(self.foe)
            if not self.chosen():
                return self._field()
            return None if self._busy() else self._now()  # a busy game shows no orders and no marks
        hers = [unit for unit in ground.standing(self.hex) if unit.human_owned_p()]
        if hers and not self.map().any_selected_special_action_p():
            return self._select(self.unit if self.unit in hers else hers[0])
        return self._act_there()

    def _select(self, unit):
        """By his portrait, as the game's own display of the platoon does it: the first click takes him
        with who stands beside him, the next him alone, and then again both."""
        import keys

        def click():
            speech.silence()  # now and not after it: the game says itself why somebody cannot come along
            if self._busy():
                return
            last = _last_said()
            self._click('Left', unit.get_USI().get_SmallPortraitSpriteI())
            self._stand(ground.anchor())
            self.foe = None
            if not self.chosen():
                speech.say(TEXTS['deselected'])
            elif unit in self.chosen():
                keys.safely(self._now)
            else:
                self._unless_the_game_did(last, TEXTS['not_chosen'] % units.name(unit))
        return click

    def toggling(self, unit):
        """A click on his portrait from a list, wherever the cursor is."""
        def toggle():
            self._stand(unit.get_HexI().get_HSI(), unit)
            return self._select(unit)
        return toggle

    def selecting(self, unit):
        """Choose him from a list. Who is chosen already stays so, with whom he is."""
        return lambda: self._now() if unit in self.chosen() else self.toggling(unit)()

    def chosen(self):
        return [sprite.get_UnitI() for sprite in self.map().get_selected_USIs()]

    def _act_there(self):
        if not self.chosen():
            return self._refuse('no_selection')
        stops, length = ground.stops(self.chosen(), self.hex) if self._too_far() else ([], 0)
        if not stops:
            return self._do_here  # what cannot be done the game says itself, and why

        return self.offer([choices.Choice(', '.join((TEXTS['steps'] % (number, length), ground.line(stop))),
                                          lambda stop=stop: self.act_on(stop), lambda stop=stop: ground.everything(stop))
                           for number, stop in stops])

    def _too_far(self):
        """Whether Enter would be a walk of more than one move: not to where the units stand themselves, nor
        at an enemy they can fire at."""
        return not (self.map().any_selected_special_action_p() or self.hex.showing_reachable_p()
                    or self.hex.showing_shootable_p() or self.hex is self.map().get_selected_USIs_HSI())

    def _do_here(self):
        if self._busy():
            return
        self._away()
        self.map().process_mouse_over(self._spot())
        self.giving = True
        self._click('Right', self.map())
        self.giving = False
        self.walking = False
        self._away()

    def _busy(self):
        """Whether the game takes no click now: in the enemy's round, while something is still going on, or
        as long as a button of its screen is on that shows how it stands with winning. It mostly says which;
        where it only refuses, the layer says it."""
        last = _last_said()
        busy = self.map().chk_GUII_locked_on_click_and_warn_p() or self.map().GUII_locked_p()
        if busy:
            self._unless_the_game_did(last, TEXTS['button_on' if self.map().VCsButton_selected_p() else 'busy'])
        return busy

    def _unless_the_game_did(self, last, words):
        """Say why something did not happen, unless the game has said something to it since."""
        news.flush()  # what the game says goes by there
        if _last_said() is last:
            speech.say(words)

    def _refuse(self, why):
        speech.say(TEXTS[why], speech.REPLACE)

    # The lists of places

    def _next_place(self):
        self._show(self.lists.step(1))

    def _previous_place(self):
        self._show(self.lists.step(-1))

    def _next_kind(self):
        self._change(1)

    def _previous_kind(self):
        self._change(-1)

    def _change(self, by):
        found = self.lists.change(by)
        if found:
            self._show(found[1], found[0] + '. ')

    def _show(self, place, before=''):
        if place:
            self._stand(place.hex, place.unit, walking=True)
            speech.say(before + place.line(), speech.REPLACE)
            self._point()

    # What takes more than a line

    def _read(self, lines, choose=None, at=0, back=None, tell=None):
        import keys
        keys.open_list(lines, keys.arrived_at, choose, at, back, tell)

    def _hex(self):
        self._read(ground.everything(self.hex))

    def _card(self):
        """Of the unit on this hex, the one she chose in a list first, or else of the selected one."""
        there = ground.standing(self.hex) or self.chosen()
        if there:
            self._read(units.card(self.unit if self.unit in there else there[0]))

    def _attack(self):
        """The combat screen of the selected units against who is here, as the mouse brings it up."""
        if not self.chosen():
            return self._refuse('no_selection')
        return None if self._busy() else self._read(self.expect(self.hex))

    def expect(self, there):
        self._stand(there)
        self._away()
        self.map().process_mouse_over(self._spot())
        lines = units.attack(self.map())
        self._away()
        return lines

    def _field(self):
        """The whole battle; Enter goes a step deeper, Escape a step back."""
        self._drop_order()
        self.offer(choices.overview(self))

    def take_on(self, foe):
        """Her units against this enemy. He stays the one she plays against until she leaves him."""
        back = self._back_to_what_is_open() or self._field

        def leave():
            self.foe = None
            back()
        self._drop_order()
        self._stand(foe.get_HexI().get_HSI(), foe)
        self.foe = foe
        self.offer(choices.against(self, foe), back=leave)

    def walk_to(self, there):
        """The cursor to this hex."""
        self._stand(there, walking=True)
        speech.say(ground.line(there), speech.REPLACE)
        return self._point

    def _fire(self):
        if not self.chosen():
            return self._refuse('no_selection')
        lines = places.fire(self.chosen())
        return self.offer([choices.Choice(line, lambda place=place: self.walk_to(place.hex)) for line, place in lines])

    # What the selected units can do, as one list; choices.py makes its lines

    def _now(self):
        self._drop_order()
        self.offer(choices.now(self), back=self._field)

    def offer(self, lines, at=0, back=None):
        """A list of choices. From one that opened out of another Escape goes back to that."""
        if not lines:
            return
        back = back or self._back_to_what_is_open()

        def tell(number):
            if lines[number].more:
                self._read(lines[number].more(), back=lambda: self.offer(lines, number, back))

        def choose(number):
            """A line with nothing behind it is read again."""
            return lines[number].do() if lines[number].do else self.offer(lines, number, back)
        self._read([line.words for line in lines], choose, at, back, tell)

    def _back_to_what_is_open(self):
        """The list she chose a line of just now, opened again at that line."""
        import keys
        return keys.reopen()

    def act_on(self, there):
        """Go there, fire there, give the order there."""
        self._stand(there)
        return self._do_here

    def _take(self, unit):
        """Select this unit alone, for what it is to do by itself. Not while the game is busy."""
        if self._busy():
            return False
        self._drop_order()
        self._stand(unit.get_HexI().get_HSI(), unit)
        last = _last_said()
        for _click in range(2):  # the first can take a leader along who cannot fire himself
            if self.chosen() != [unit]:
                self._click('Left', unit.get_USI().get_SmallPortraitSpriteI())
        if self.chosen() != [unit]:
            self._unless_the_game_did(last, TEXTS['not_chosen'] % units.name(unit))
        return self.chosen() == [unit]

    def sending(self, unit, there):
        """Take this unit and let it go there."""
        def send():
            if self._take(unit):
                self._stand(there)
                self._do_here()
        return lambda: send

    def engaging(self, foe, unit=None, order=None):
        """Let the selected units, or this one alone, fire at him, or give it that order for him: there where
        he is by then. On a hex he has left the same click would be a walk."""
        def engage():
            if self._busy():
                return
            if foe not in places.enemies():
                self._refuse('foe_gone')
            elif not unit or self._take(unit):
                if order:
                    unit.get_USI().find_special_action_ButtonI_by_state(order).click()
                self._stand(foe.get_HexI().get_HSI())
                self._do_here()
        return lambda: engage

    def _end_round(self):
        if self._busy():
            return None
        return self.map().get_ModelI().curr_PlayerI_end_player_round

    def sizing_up(self, kind, unit, foe):
        """What to expect of it: the game draws its combat screen only for a unit that is selected."""
        return lambda: units.expect(kind, unit, foe) if self._take(unit) else []

    def towards(self, there):
        """The places on the way to a hex out of reach where the units can stop now."""
        self._stand(there)
        return self._act_there()

    def arming(self, order):
        """An order from the list: when it needs somebody or some place, that is the next list."""
        import keys

        def give():
            order.click()
            if self.map().any_selected_special_action_p() and self.map().no_active_PlanReqIs_p() \
                    and not self.map().get_InterfaceI().get_ModalI():
                keys.safely(self._aim)
        return lambda: give

    def _aim(self):
        """Whom the active order can be given to. Escape takes the order back, and so does having nobody."""
        lines = choices.aim(self)
        if lines:
            return self.offer(lines, back=self._now)
        self._drop_order()
        return self._refuse('no_target')

    def point_out(self):
        """For an order that an empty hex can be meant with: only she knows which."""
        self._stand(ground.anchor())
        self._refuse('aim')

    def active(self):
        """The buttons of the order that is active, one per selected unit that gives it."""
        states = [(sprite, sprite.get_special_action_state()) for sprite in self.map().get_selected_USIs()]
        return [button for sprite, state in states if state
                and (button := sprite.find_special_action_ButtonI_by_state(state))]

    def _drop_order(self):
        """As its button does it. The hook on that says that it is off."""
        for button in self.active():
            if button.selected_p():  # one can take the other along
                button.click()

    # Orders

    def buttons(self):
        """The orders of the selected units that are on the screen: a leader's and his men's are two rows."""
        rows = [row for sprite in self.map().get_selected_USIs()
                for row in (sprite.SpecialActionsRowI, sprite.SpecialActionsRowSecondaryI) if row]
        return [items.Item([button]) for row in rows for button in row.get_WidgetIs() if button.draw_f]

    def all_orders(self):
        """Every order with its key and what it does or why not; one that cannot be given is read again."""
        import keys
        orders = self.buttons()
        if not orders:
            return self._refuse('no_orders' if self.chosen() else 'no_selection')
        names = [item.brief() for item in orders]
        own_keys = {command: key for key, command in keys.NAMED[self.keys].items()}  # the game has none for rest
        # A leader and his men can both creep: only then is it said whose order it is.
        return self.offer([choices.Choice(
            sentences.order(name, units.name(item.control.get_UnitI()) if names.count(name) > 1 else None,
                            item.control.get_hotkey_name_for_user() or own_keys.get(item.control.special_action_state, ''),
                            item.help()), None if item.control.disabled_p() else self.arming(item))
            for name, item in zip(names, orders, strict=True)])

    _orders = all_orders

    def _rest(self):
        """By its button: the game's own key for it reaches nothing."""
        orders = self.buttons()
        order = next((item for item in orders if item.control.special_action_state == 'rest'), None)
        if order and order.control.disabled_p():
            return speech.say(order.line(), speech.REPLACE)
        if order:
            return order.click
        return self._refuse('no_rest' if orders else 'no_orders' if self.chosen() else 'no_selection')

    def armed(self, button):
        """An order has become active, by its key or from the list. The game does it per unit."""
        import keys
        if button.selected_p() and self.order != button.special_action_state:
            self.order, self.armed_by = button.special_action_state, keys.pressing
            speech.say(items.Item([button]).brief(), speech.REPLACE)

    def released(self, button):
        """It ends by itself once it has been carried out, with one target even at the key that made it
        active, or with a choice in a dialog: only that a later key here takes it back is said."""
        import keys
        if self.order == button.special_action_state:
            self.order = None
            if keys.pressing == self.asked != self.armed_by and not self.giving:
                speech.say('%s, %s' % (button.gen_mouse_over_title_txt().rstrip(' :'), TEXTS['off']))

    def cancelling(self):
        self.selected = self.chosen()

    def cancelled(self):
        """The game's Escape takes back an order, then the selection, then opens the menu."""
        self.walking = False
        if self.selected and not self.chosen():
            speech.say(TEXTS['deselected'], speech.REPLACE)


def _last_said():
    return speech.history[-1] if speech.history else None


_open = None  # the battle that is on


def at(key_map):
    """The battlefield, for a key that arrived while nothing lies over it, or None."""
    global _open
    from hex_game import pl_interface
    from hex_game.util.gt_debug_utils import get_GEI_early
    engine = get_GEI_early()
    interface = engine and engine.get_InterfaceI()
    if not isinstance(interface, pl_interface.PLTacScenarioInterface) or interface.get_ModalI() \
            or key_map is not interface.get_ControllerMapI():
        return None
    game_map, display = ground.view(), interface.get_GDI()
    if not game_map or game_map not in display.get_ViewIs() or display.find_ScenSplashScrnI():
        return None  # a menu lies over it, or the splash screen, which any key takes away
    if not _open or _open.map() is not game_map:
        if not ground.anchor():
            return None
        _open = Battlefield(game_map)
    import keys
    _open.asked = keys.pressing
    if game_map.get_HUDI():
        _open._away()  # her real pointer lies on an enemy, and the game looked at it once more
    return _open


def install():
    from hex_game import pl_controller, unitsprite
    button, game_keys = unitsprite.UnitSpecialActionButton, pl_controller.PLTacControllerMap
    before(game_keys, 'general_cancel', lambda *_: _open and _open.cancelling())
    after(game_keys, 'general_cancel', lambda *_: _open and _open.cancelled())
    after(button, 'turn_on_selected', lambda button, _: _open and button.get_UnitI().human_owned_p() and _open.armed(button))
    after(button, 'turn_off_selected', lambda button, _: _open and _open.released(button))
