"""One line of a screen: what it is called, how it stands, what the game says about it, and what can
be done with it. screens.py puts the lines of a screen in order; aid.py, sheet.py and pictures.py have
kinds of their own.

A button without a word has no name of its own: screens.json gives those, by class, or the file of
the picture on it is named after the words on that. What neither knows is spoken by its class.
"""
import json
import os
import re

import sentences

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'screens.json'),
          encoding='utf-8') as _file:
    KNOWN = json.load(_file)
NAMES = KNOWN['names']


class Item:
    """A sprite, or a row of them that the game treats as one."""
    covers = False  # whether it lies over the whole screen, as a letter does
    ours = False    # whether Enter opens something of the layer's own, with open(), and clicks nothing

    def __init__(self, sprites, control=None):
        self.sprites, self.control = sprites, control or sprites[0]
        self.key = sprites[0]  # by which the same line is found again when the screen is asked anew
        self.acts_on = None    # for a button that does something with the chosen row: that row

    def name(self):
        words = ', '.join(text for text in map(text_on, self.sprites) if text)
        title = ask(self.sprites[0], 'gen_mouse_over_title_txt')
        return sentences.named(title, words) or NAMES.get(type(self.sprites[0]).__name__) \
            or _written_on(self.sprites[0])

    def value(self):
        """'on', '80%', 'selected': what the game shows by a tick, a slider or a colour."""
        from hex_game import sliders, widgets
        if isinstance(self.control, widgets.CheckBox):  # a radio button is one as well
            return sentences.TEXTS['on' if self.control.selected_p() else 'off']
        if isinstance(self.control, sliders.SliderRoot):
            return self.control.get_SliderHandleI().gen_mouse_over_txt()
        if isinstance(self.control, widgets.TextInputField):
            typed = str(self.control.get_final_user_txt())
            return typed if typed != self.name() else None
        return self.acts_on or (sentences.TEXTS['selected'] if self.control.selected_p() else None)

    def help(self):
        return ask(self.sprites[0], 'gen_mouse_over_txt')

    def brief(self):
        name, value = self.name() or type(self.sprites[0]).__name__, self.value()
        return '%s, %s' % (name.rstrip('.: '), value) if value else name

    def line(self):
        return sentences.explained(self.brief(), self.help())

    def clickable(self):
        from hex_game import scrollable_pick_lists, widgets
        heading = scrollable_pick_lists.HeaderMixIn
        return isinstance(self.control, (widgets.ButtonMixIn, widgets.TextInputField)) \
            and not isinstance(self.control, heading) \
            and not isinstance(self.control.get_PackagerI(), heading)

    def picks(self):
        """Whether it is a row of campaigns, scenarios or saves, that START or LOAD acts on."""
        from hex_game import scrollable_pick_lists
        return self.clickable() and isinstance(self.control, scrollable_pick_lists.PickListMultiLabelChoice)

    def opens(self):
        """Whether a right click on it opens something: arrow right does that."""
        return False

    def slides(self):
        """Whether the arrows left and right change its value."""
        from hex_game import sliders
        return isinstance(self.control, sliders.SliderRoot)

    def slide(self, by):
        """A tenth of the way, as the mouse drags it."""
        handle = self.control.get_SliderHandleI()
        handle.drag_by_mouse((by * handle.get_SliderBarI().get_own_ref_rect().width / 10, 0))

    def click(self, right=False):
        from hex_game import event
        place = self.control.calc_SurfaceI_group_draw_rect().center
        if right:
            self.control.process_MouseRightButtonDownEveI(event.MouseRightButtonDownEvent(place))
            self.control.process_MouseRightButtonUpEveI(event.MouseRightButtonUpEvent(place))
        else:
            self.control.process_MouseLeftButtonDownEveI(event.MouseLeftButtonDownEvent(place))
            self.control.process_MouseLeftButtonUpEveI(event.MouseLeftButtonUpEvent(place))


def ask(sprite, question):
    """The game's answer on one line. A figure can be a number, such as the loyalty that was earned."""
    answer = getattr(sprite, question)()
    return on_one_line(str(answer)) if isinstance(answer, (str, int)) and answer is not False else None


def on_one_line(text):
    """Without the rules the game draws with dashes."""
    return ' '.join(re.sub('-{4,}', ' ', text).split())


def _written_on(sprite):
    """The words on the picture of a button between two scenarios, from the name of its file, such as
    'end_your_journey_color.png'. The game picks another picture when the campaign is over."""
    from hex_game import pl_main_inter_scenario_view
    if not isinstance(sprite, pl_main_inter_scenario_view.PLMainInterScenarioButtonRoot):
        return None
    style = sprite.get_GUII().get_curr_image_style_ext()
    name = sprite.gen_image_filename(sprite).partition(style + '.')[0].removesuffix('_button')
    return name.replace('_', ' ').capitalize()


def text_on(sprite):
    """What stands on it, when that is a word: one character is a pictogram, but a figure is a
    figure."""
    from hex_game import scrollable_pick_lists, widgets
    if isinstance(sprite, widgets.LabelValPairSprite):  # 'The Men:' and 'Minor Victory'
        return ' '.join(filter(None, (ask(sprite, 'gen_label_txt'), ask(sprite, 'get_val_txt'))))
    if isinstance(sprite, scrollable_pick_lists.PickListMultiLabelChoice):
        return ask(sprite.get_FontSpriteI(), 'get_txt')  # the file name as the screen writes it
    text = ask(sprite, 'get_txt') if hasattr(sprite, 'get_txt') else None
    return text if text and (len(text) > 1 or text.isdigit()) else None


def corner(item):
    rect = item.sprites[0].calc_SurfaceI_group_draw_rect()
    return rect.y, rect.x
