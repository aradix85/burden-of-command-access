"""The pictures on a screen that carry text, as lines of that screen: one line per paragraph. Used by
screens.py; images.py has them read.

A picture that is still being read, or without a word on it, is one line that says so.
"""
import os

import images
import sentences
from items import Item


class Picture(Item):
    """One paragraph on a picture. A picture that covers the screen, such as a letter, is all there is
    to read until a click takes it away."""

    def __init__(self, sprite, image, number, text, covers):
        super().__init__([sprite])
        self.image, self.text, self.covers = image, text, covers
        self.key = image, number

    def unread(self):
        return images.paragraphs(self.image) is None

    def name(self):
        return self.text

    def value(self):
        return None

    def help(self):
        return None

    def clickable(self):
        return self.covers

    def click(self, right=False):
        from hex_game import event
        self.control.process_MouseLeftButtonUpEveI(event.MouseLeftButtonUpEvent((0, 0)))


def lines(sprite, image, covers=True):
    found = images.paragraphs(image)
    if not found:
        found = [sentences.TEXTS['picture' if found is None else 'wordless']]
    return [Picture(sprite, image, number, text, covers) for number, text in enumerate(found)]


def _file(sprite):
    """Where its picture is. The game's gen_image_path goes by the class, and each page has its own."""
    return os.path.join(sprite.get_image_folder_path(sprite),sprite.image_filename)


def paper(view):
    """A letter or a newspaper, between two scenarios."""
    return lines(view, view.image_full_path or view.image)


def help_sheet(view):
    """The pictures that explain attending to the men, or None when they are not in front."""
    sheet = view.AidViewCheatSheetSpriteI
    if sheet and sheet.alive_p():
        backdrop = sheet.get_BackdropSpriteI()
        return lines(sheet, _file(backdrop))
    return None


def with_page(view, items):
    """The field manual, and the credits: the subjects, then the open page between the buttons that
    turn it."""
    prior, following = ([item for item in items if item.control is button]
                        for button in view.get_NavButtonIs())
    page = view.get_TopicContainerSpriteI().get_WrappedI()
    rest = [item for item in items if item not in prior + following]
    return rest + prior + lines(page, _file(page), covers=False) + following


def mindset(tag, view):
    """The poster that explains a mindset, which the game shows on pointing at it."""
    from hex_game import unit_mindsets_gui
    poster = unit_mindsets_gui.UnitMindSetDiamondMouseOverBackdropSprite
    folder = view.get_ModelI().get_StoryTellerI().get_curr_stories_folder_path()
    return '%s/%s/mindset_%s_descrip%s%s' % (
        folder, poster.images_folder_name, tag, view.get_GUII().get_curr_image_style_ext(),
        poster.image_file_ext)
