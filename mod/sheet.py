"""A character sheet as a list: the name, the eight mindsets with their strength, what the game says
about them, and the buttons. Used by screens.py.

The mindsets are a wheel of eight pictures. A line gives the name, the strength and the game's motto
for it. Enter opens what the game shows on pointing at one, as a list that Escape closes: how it
stands with this man, and once it has been read the poster that explains it.

While the sheet is edited there are two more: the portrait and the insignia, rows of pictures of which
one is chosen. The game has no words for them, so a line says which of how many, and the arrows left and
right change it.
"""
import images
import pictures
import sentences
from items import Item, ask, corner, on_one_line


class Mindset(Item):
    ours = True

    def __init__(self, mindset, sprite, view):
        super().__init__([sprite])
        self.mindset, self.view = mindset, view
        self.key = mindset

    def name(self):
        return self.mindset.tag.replace('_', ' ')

    def value(self):
        level = str(self.mindset.get_unit_mindset_level_n())
        return '%s, %s' % (level, sentences.TEXTS['inactive']) if self.mindset.inactive_p() else level

    def help(self):
        return self.mindset.slogan

    def clickable(self):
        return True

    def open(self):
        import keys
        status = self.view.get_UnitI().gen_unit_mindset_mouse_over_status_str(self.mindset.tag)
        lines = [*filter(None, map(on_one_line, status.splitlines()))]
        keys.open_list(lines, keys.arrived_at)
        images.when_read(pictures.mindset(self.mindset.tag, self.view), lines.extend)


class Pick(Item):
    """The row of portraits, or of insignia, of which one is chosen."""

    def __init__(self, row):
        super().__init__([row])

    def _open_to_her(self):
        """Those she can choose: an insignia another platoon carries is not."""
        return [picture for picture in self.control.get_PickSpriteIs()
                if picture.selectable_p() or picture is self.control.find_selected_PickSpriteI()]

    def name(self):
        return ask(self.control.TitleSpriteI, 'get_txt')

    def value(self):
        choices = self._open_to_her()
        return sentences.TEXTS['which_of'] % (choices.index(self.control.find_selected_PickSpriteI()) + 1,
                                              len(choices)) if self.slides() else None

    def help(self):
        return None

    def clickable(self):
        return False

    def slides(self):
        return self.control.editable_p() and len(self._open_to_her()) > 1

    def slide(self, by):
        choices = self._open_to_her()
        there = choices.index(self.control.find_selected_PickSpriteI()) + by
        if 0 <= there < len(choices):
            choices[there].turn_on_selected()


def items(view):
    from hex_game import character_sheet, widgets
    names, titles, wheel, notes, buttons = [], [], [], [], []
    for sprite in view.get_active_SpriteIs():
        if isinstance(sprite, character_sheet.UnitMindSetsWheelSprite):
            wheel = [Mindset(mindset, sprite, view) for mindset in view.get_UnitI().UnitMindSetIs]
        elif isinstance(sprite, character_sheet.InactiveUnitMindSetMsg):
            notes.append(Item([sprite]))
        elif sprite.draw_f and isinstance(sprite, character_sheet.MainPortraitNameInputField):
            names.append(Item([sprite]))
        elif sprite.draw_f and isinstance(sprite, character_sheet.MainPortraitNameTitleSprite):
            titles.append(Item([sprite]))
        elif sprite.draw_f and sprite.mouseable_p() and isinstance(sprite, widgets.MessageButton) \
                and ask(sprite, 'get_txt'):
            buttons.append(Item([sprite]))
    picks = [Pick(row) for row in (view.get_PortraitPickRowI(), view.get_InsigniaPickMatrixI())
             if row and view.edit_mode_p()]
    return (names or titles) + picks + wheel + notes + sorted(buttons, key=corner)
