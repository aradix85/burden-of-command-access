"""The lines the layer composes itself. Pure: plain data in, one line out, no game.

Almost everything the layer speaks is the game's own text, passed on. What it has to put together
is put together here, and every word of ours that is spoken stands in texts.json beside this file,
so that it can be translated without touching code.
"""
import json
import os
import re

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'texts.json'),
          encoding='utf-8') as _file:
    TEXTS = json.load(_file)


def titled(title, text):
    """Two texts of the game that belong together: a title with its text, a button with what it
    does, an arrow with what it points at."""
    if not title or not text:
        return title or text
    return title + (' ' if title.endswith(('.', '!', '?', '"')) else '. ') + text


def named(title, text):
    """What a thing on a screen is called: the text on it, with the game's title for it in front when
    the two have no word in common: 'Men Victory Conditions. Scripted by events.'"""
    if not title or not text:
        return text or title
    common = any(word.strip('?!.,').lower() in text.lower() for word in title.split() if len(word) > 3)
    return text if common else titled(title, text)


def explained(brief, help_text):
    """A line of a screen: the thing with its state, then what the game says on pointing at it. Not
    when that only says the name again."""
    if help_text and help_text.lower() != brief.partition(',')[0].lower():
        return titled(brief, help_text)
    return brief


def said_by(name, text):
    """A text the game shows above a unit: who it stands above, then the text."""
    return '%s: %s' % (name, text) if name else text


def message(name, title, text):
    """A message of the game: who it stands above, its title, its text. None when it says nothing.
    In the tutorials the game writes an arrow from the picture to its word: '<- HIDING'.

    A title without a text names its units itself, 'Lt. Wilson Out of Action!': then the name goes
    before it only when it says more, as it does for an enemy, whose side the title leaves out.
    """
    title, text = (title or '').strip(), (text or '').strip().removeprefix('<- ')
    if title and not text:
        return title if name and name in title else said_by(name, title)
    return said_by(name, titled(title, text)) if text else None


def pointed(text, button):
    """The text of an arrow on a button, with the button's name unless the text holds it already."""
    return text if button.lower() in text.lower() else titled(text, button)


def unit_change(name, kind, net, shown, texts):
    """A change in a unit's state: the unit, what changed, by how much, and the game's word for why.

    kind is the class of the sprite the game shows the change with; texts['unit_changes'] gives the
    words, and a class the file does not know is spoken by its own name. shown is what the game
    writes: the size of the change, with in the tutorials a word behind it, '1 <- From Morale Loss';
    a question mark for an enemy in the fog of war, where the colour still gives the direction away;
    a word alone, 'Rested!', which then says it all; or nothing, for a picture per point.
    """
    size, _, why = shown.rpartition('<- ')
    if not size and any(map(str.isalpha, why)):
        return said_by(name, why.strip())
    words = texts['unit_changes'].get(kind, kind)
    if '?' in shown:
        change = texts['up' if net >= 0 else 'down']
    else:
        change = '%+d' % net if net else '0'
    if size and why.strip(' !').lower() in words.lower():
        why = ''
    return said_by(name, '%s %s%s' % (words, change, ', ' + why.strip() if size and why else ''))


def keys_lines(layer, game, texts):
    """Which keys work here, a line per thing a key does: the layer's own first, then the game's,
    in the order of its table.

    layer: (key name, command) per key of the layer.
    game:  (key name, modifier masks the game asks for, method name) per key in the game's table.

    The game names a key by the method it calls. texts['game_keys'] gives the words for a method;
    null there is a developer's function a player has no use for, and it is left out. A method the
    file does not know is spoken by its own name, so that a key an update adds is heard and not
    hidden. Keys that do the same share one line.
    """
    keys_per_words = {}

    def add(words, key):
        before, space, last = key.rpartition(' ')
        key = before + space + texts['key_names'].get(last, last)
        keys = keys_per_words.setdefault(words, [])
        if key not in keys:
            keys.append(key)

    for key, command in layer:
        add(texts['layer_keys'][command], key)
    for key, modifiers, method in game:
        words = texts['game_keys'].get(method, method.replace('_', ' '))
        if words is not None:
            add(words, ' '.join([texts['modifiers'][str(mask)] for mask in modifiers] + [key]))
    return ['%s %s' % (', '.join(keys), words) for words, keys in keys_per_words.items()]


def counted(what, number):
    """'1 order', '3 orders': the words for one and for more stand in the text file."""
    one, more = TEXTS['counted'][what]
    return one if number == 1 else more % number


def _ordinal(digits):
    ending = 'th' if digits[-2:-1] == '1' else {'1': 'st', '2': 'nd', '3': 'rd'}.get(digits[-1:], 'th')
    return digits + ending if digits.isdigit() else digits


def in_full(name):
    """A unit's name as it is said: the game shortens it to fit under a portrait, '1Squad/2Plt'."""
    for short, words in TEXTS['unit_names']:
        name = re.sub(short, lambda found, words=words: words.format(*map(_ordinal, found.groups())), name)
    return name


def numbered(working_name, kind):
    """A unit its designer only gave a working name, 'UStank 1': what it is instead, with that number, unless
    its kind has one of its own. Two numbers, 'Uk 1 4', are squad and platoon with one designer and the other
    way round with the next: those stay as they are."""
    kind, numbers = in_full(kind), re.search(r'\d+( \d+)*$', working_name).group()
    if re.match(r'\d+(st|nd|rd|th) ', kind):
        return kind
    return '%s %s' % ((kind, numbers) if ' ' in numbers else (_ordinal(numbers), kind))


def led_by(what, leader, hers):
    """'Wilson's 1st Squad', or 'your 1st Squad' when she leads it herself: the leader's name says which
    platoon it is, so that need not be said."""
    what = re.sub(TEXTS['platoon_in_a_name'], '', what)
    return TEXTS['led_by_her'] % what if hers else TEXTS['led_by'] % (re.sub(TEXTS['rank_in_a_name'], '', leader), what)


def unit(name, selected, left, idle, shown, morale, suppression):
    """One of her own units: who, what it can still do, how it bears up. left is what it has left, idle
    whether it may do nothing this round all the same, shown what the game draws beside it, such as
    tired, morale the game's word."""
    return ', '.join(filter(None, (
        name, selected and TEXTS['selected'], left, idle and TEXTS['not_this_round'], *shown, morale.lower(),
        suppression and '%s %d' % (TEXTS['suppression'], suppression))))


def chance(probability):
    """The game draws a meter and no figure, so the layer says it as roughly as a meter is read."""
    return TEXTS['chance'] % (10 * round(probability * 10))


def row(label, value, help_text):
    """A row of the unit card or the combat screen: label, value, and what the game explains to it. The
    game writes a minus as '- - '."""
    label = ' '.join(str(label).split())
    value = ' '.join(str(value).split()).replace('- -', '--').replace('- -', '--')
    return explained(' '.join(filter(None, (label, value))), help_text)


def enemy(name, spent, morale, moving=None):
    """An enemy the player has identified: who, whether he can do anything more, and how he bears up."""
    return ', '.join(filter(None, (name, spent and TEXTS['spent'], moving, morale.lower())))


def under_fire(there, on_the_way):
    """Whether the enemy can fire at a unit where it goes, on the way there, or both."""
    return TEXTS['here_and_on_the_way'] if there and on_the_way else TEXTS['on_the_way'] if on_the_way \
        else TEXTS['marks']['enemy_targetable'] if there else None


def place(signs, terrain, cover, where, fired_at, number, on_the_way=False):
    """Somewhere a unit can go: what it is, its cover, where, and whether the enemy can fire there."""
    return ', '.join(filter(None, (
        signs, terrain, cover, where, under_fire(fired_at, on_the_way),
        number > 1 and TEXTS['hexes_of_it'] % number)))


def exchange(there, back, several):
    """What a shot is expected to do, and what comes back: pairs of a unit of hers and what happens to it,
    named only when several fire."""
    return ', '.join(filter(None, (
        there and TEXTS['expect_there'] % there,
        *(TEXTS['expect_back'] % (name if several else TEXTS['yours'], words) for name, words in back),
        not back and TEXTS['no_fire_back'])))


def glance(turn, last_turn, leader, able, foes, in_reach, hit):
    """The whole battle in one line: who leads and how many can still act, how many enemies there are and at
    how many she can fire now, and how many of hers can be fired at."""
    return '. '.join(filter(None, (
        ', '.join(filter(None, (TEXTS['turn'] % (turn, last_turn), leader and TEXTS['leads'] % leader,
                                counted('able', able)))),
        ', '.join((counted('in_view', foes), counted('in_reach', in_reach))) if foes else TEXTS['no_foes'],
        hit and counted('in_danger', hit))))


def heading(paragraphs, words=12):
    """The beginning of a text, by which she knows it again."""
    first = ' '.join(paragraphs).split()
    return ' '.join(first[:words]) + ('...' if len(first) > words else '')


def first_keys(named, first, texts):
    """The few keys that are enough for a battle, and a last line behind which the others are."""
    keys = [(key, command) for command in first for key, its in named.items() if its == command]
    return ['%s %s' % (texts['key_names'].get(key, key), texts['layer_keys'][command]) for key, command in keys] \
        + texts['first_keys']


def group(name, men, ready, foes, near, hit):
    """A platoon: how many units and how many of them can still act, how many enemies it stands against,
    how far the nearest of all is, None without one, and at how many of its units an enemy can fire."""
    against = [counted('foes', foes), counted('nearest', near)] if foes else \
        [TEXTS['no_foes'] if near is None else counted('elsewhere', near)]
    return ', '.join(filter(None, (
        name, counted('men', men), ready < men and TEXTS['ready'] % ready, *against, hit and TEXTS['hit'] % hit)))


def sides(key, where):
    """What lies along a hex and on which sides."""
    return '%s %s' % (key.replace('_', ' '), ', '.join(where))


def order(name, whose, key, help_text):
    """An order of a unit: its name, whose it is when that is said, the key the game has for it, and what
    it does or why it cannot be given."""
    return explained(', '.join(filter(None, (name.rstrip(' :'), whose, key.lower()))), help_text)


def hex_line(marks, here, terrain, cover, where):
    """One hex: what can be done there, what stands there, the terrain, its cover, and where it is from
    the units she has selected."""
    return ', '.join(filter(None, (*marks, *here, terrain, cover, where)))


def terrain(keys):
    """The game's own words for a hex. Plain ground is only said where nothing else lies on it, and what
    has no word, a squad that fell there, is left out."""
    words = [key.replace('_', ' ') for key in keys if key]
    return ', '.join([word for word in words if word not in TEXTS['plain_ground']] or words)
