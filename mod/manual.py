"""What there is to read again, from every place in the game: its field manual, and what stood on the papers and
pictures she has come past since it started. The game opens the manual only in a battle, behind a button, and
shows most pictures once.

The subjects of the manual are text, their pages are pictures. So a subject opens with its title, and its pages
join the list one after the other as images.py has read them, a few seconds each the first time.
"""
import csv
import glob
import os

import images
import sentences
import speech

seen = {}  # what stood on a paper or a picture, its paragraphs, the last one last


def remember(paragraphs):
    """Of a picture with words on it, once it has been read."""
    if paragraphs and paragraphs is not images.UNREADABLE:
        text = tuple(paragraphs)
        seen.pop(text, None)
        seen[text] = list(paragraphs)


def subjects(entries=None):
    """Pairs of a title and the pictures of its pages, from the game's own table."""
    if not entries:
        import game
        (entries,) = glob.glob(os.path.join(glob.escape(game.GAME), 'hex_game', '*', 'help', 'bocopedia_entries.csv'))
    with open(entries, encoding='utf-8', errors='replace', newline='') as file:
        rows = [[cell.strip() for cell in row] for row in csv.reader(file)]
    pages = [(row[0], [os.path.join(os.path.dirname(entries), page + '.png') for page in row[1:] if page])
             for row in rows if row and row[0]]
    return [(title, [page for page in its if os.path.isfile(page)]) for title, its in pages]


def open_at(key_map, event):
    """The subjects, and behind them what she has read, the last first."""
    import keys
    manual, papers = subjects(), list(seen.values())[::-1]
    back = keys.again()

    def choose(number):
        if number < len(manual):
            return _subject(key_map, *manual[number])
        return keys.open_list(papers[number - len(manual)], key_map, came_from=keys.reopen(), text=True)
    keys.open_list([title for title, _pages in manual] + [sentences.TEXTS['read_before'] % sentences.heading(paper)
                                                         for paper in papers], key_map, choose, came_from=back, text=True)


def _subject(key_map, title, pages):
    """Its title and its paragraphs. Where a page still has to be read stands a line that says so; whoever waits
    there hears the page once it is."""
    import keys
    waiting = sentences.TEXTS['being_read']
    lines = [title, waiting] if pages else [title]

    def page(number):
        def join(found):
            on_it = keys.shown(lines) and keys.reading.at == len(lines) - 1
            more = number + 1 < len(pages)
            lines[-1:] = (found or [sentences.TEXTS['wordless']]) + [waiting] * more
            if on_it:
                speech.say(keys.reading.line(), speech.REPLACE)
            if more:
                page(number + 1)
        images.when_read(pages[number], join)
    keys.open_list(lines, key_map, at=int(bool(pages) and images.paragraphs(pages[0]) is None),
                   came_from=keys.reopen(), text=True)
    if pages:
        page(0)
