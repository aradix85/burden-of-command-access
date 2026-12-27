"""Attending to the men, between two scenarios, as a list: what there is to spend, then every man,
and under the man who is chosen what can be done for him. And the report on who fell out, at the end
of a scenario. Used by screens.py.

The game puts some 250 signs on this screen that say something on pointing, most of them the same on
every portrait. A line here is a whole: a stock with its size, a man with what ails him, a remedy with
what it does and costs.
"""
import sentences
import units
from items import Item, ask, corner


def _status(portrait):
    """'R&R', 'Minor Wound (Returning!)': what is written over the foot of a portrait, if anything."""
    message = portrait.get_PortraitStatusMsgI()
    return ask(message, 'get_txt') if message else None


class Stock(Item):
    """Loyalty, prestige, replacements, and what the last scenario earned."""

    def value(self):
        return self.control.get_AidAttrValSpriteI().get_txt()


class Man(Item):
    """A portrait. Enter chooses him: his remedies then stand under him. Arrow right opens his
    character sheet."""

    def __init__(self, sprite, chosen):
        super().__init__([sprite])
        self.chosen = chosen  # asks the screen who is chosen now

    def name(self):
        return units.name(self.control.get_UnitI())

    def value(self):
        unit = self.control.get_UnitI()
        ails = ['%s %d' % (words, getattr(unit, attribute))
                for attribute, words in sentences.TEXTS['ailments'].items() if getattr(unit, attribute, 0)]
        ails.append(_status(self.control))
        aided = getattr(self.control, 'AidedSpriteI', None)
        if aided and aided.show_p():
            ails.append(aided.mouse_over_title_txt.rstrip('!').lower())
        if self.chosen() is unit:
            ails.insert(0, sentences.TEXTS['selected'])
        return ', '.join(filter(None, ails)) or None

    def clickable(self):
        return True

    def opens(self):
        return True

    def help(self):
        return None


class Casualty(Item):
    """A man on the report, with what became of him."""

    def __init__(self, unit):
        super().__init__([unit.get_USI().get_MediumPortraitSpriteI()])
        self.unit = unit

    def name(self):
        return units.name(self.unit)

    def value(self):
        return _status(self.control) or None

    def help(self):
        return None


class Remedy(Item):
    """The button that pays for one ailment or quality of the chosen man, or takes that back."""

    def name(self):
        box = self.control.get_AidEditWidgetI()
        return '%s %s. %s' % (box.get_attr().replace('_', ' '), box.get_AidAttrValSpriteI().get_txt(),
                              ask(self.control, 'gen_mouse_over_title_txt'))

    def value(self):
        return None


def out_of_action(view):
    from hex_game import vc_modal
    buttons = [Item([sprite]) for sprite in view.get_candidate_moused_over_SpriteIs(None)
               if isinstance(sprite, vc_modal.OOAViewButtonRoot)]
    return [Casualty(unit) for unit in view.get_UnitIs_for_OOAModalI()] + sorted(buttons, key=corner)


def items(view):
    from hex_game import aid_view, portrait_sprite, widgets
    chosen = view.get_AidUnitContainerSpriteI().get_UnitI
    stocks, men, remedies, rest = [], {}, [], []
    for sprite in view.get_candidate_moused_over_SpriteIs(None):
        if isinstance(sprite, aid_view.AidModelWidget):
            stocks.append(Stock([sprite]))
        elif isinstance(sprite, aid_view.EditButtonSprite):
            # Taking back is only worth a line when there is something to take back.
            if not sprite.disabled_p() or sprite.pay_cost_for_p():
                remedies.append(Remedy([sprite]))
        elif isinstance(sprite, portrait_sprite.PortraitRootSprite):
            men.setdefault(sprite.get_UnitI(), Man(sprite, chosen))
        elif isinstance(sprite, widgets.MessageButton) and ask(sprite, 'get_txt'):
            rest.append(Item([sprite]))
    lines = sorted(stocks, key=corner)
    for man in sorted(men.values(), key=corner):
        lines.append(man)
        if man.control.get_UnitI() is chosen():
            lines += sorted(remedies, key=corner)
    return lines + sorted(rest, key=corner)
