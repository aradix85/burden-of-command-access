"""From the loose lines a recogniser finds on an image to what a player reads one by one: paragraphs,
in reading order. Pure.

A line is (text, x, y, width, height, confidence), in any unit, y downwards. Lines that follow each
other closely are a block. Where nothing stands across the whole width the page is cut; between two
cuts, blocks of prose beside each other are columns and come one after the other.

Short blocks beside each other are the cells of a table. A long column gives a paragraph per row; a few
lines beside a few others are one paragraph, first all of the one and then all of the other, for three
names beside three values can be three rows or three things that are said of all three. A guess there
would be a false rule of the game.
"""
import re
from itertools import pairwise
from statistics import mean, median
from typing import NamedTuple

SURE = 0.6    # below this a line is handwriting, a pictogram or a stain that was read as letters
CERTAIN, FEW = 0.9, 7  # with fewer letters in words it was certain of, it is a photograph
WORD = re.compile(r'[^\W\d_]{2,}')
SAYS = re.compile(r'\w|^[+-]{1,3}$')       # a letter, a figure, or the plus or minus of an advantage
HEX = re.compile(r'\d{1,2}[.,]\d{1,2}')    # the number the map shows on every hex
CELL = 20     # characters: lines shorter than this on average are those of a table
LONG = 4      # lines: from here on a column has a row per line
APART = 8     # line heights: cells further from each other than this are not of one table
NEXT = '; '   # between two cells

HOUR = r'\d{4}(?: ?- ?\d{4})?'             # '0430', '0001 - 0705'
MARK = r'\(?(?:\d{1,2}|[a-z])[.)]'         # '2)', '(2)', 'a.'
MARGIN = re.compile('%s|%s' % (HOUR, MARK))
STARTS = re.compile(r'[•*] |- (?=[A-Z\d])|(?:%s|%s) ' % (HOUR, MARK))  # what begins a paragraph
UNFINISHED = re.compile(r"\b(?:a|an|and|as|at|by|for|from|in|is|of|on|or|per|the|to|with)$|=$")
SENTENCE = re.compile(r'[.!?)]["\']*$')     # the end of one


class Line(NamedTuple):
    text: str
    x: float
    y: float
    width: float
    height: float
    confidence: float = 1
    row: bool = False  # made of the cells of a table: it stands by itself

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height

    @property
    def middle(self):
        return self.y + self.height / 2


class Block:
    """Lines under each other, or blocks beside each other that are the cells of a table."""

    def __init__(self, lines, cells=False, beside=()):
        self.lines, self.cells, self.beside = lines, cells, beside
        parts = beside or lines
        self.x, self.y = min(part.x for part in parts), min(part.y for part in parts)
        self.right, self.bottom = max(part.right for part in parts), max(part.bottom for part in parts)
        self.height = self.bottom - self.y
        self.letter = median(line.height for line in lines)

    def paragraphs(self):
        if self.beside:
            return [NEXT.join(cell.in_one() for cell in self.beside)]
        return _paragraphs(self.lines)

    def in_one(self):
        text = self.lines[0].text
        for line in self.lines[1:]:
            runs_on = line.text[0].islower() or text[-1] in ':,;-' or UNFINISHED.search(text)
            text = _joined(text, line.text) if runs_on else '%s, %s' % (text, line.text)
        return text


def paragraphs(lines):
    lines = [Line(*line) for line in lines]
    if sum(len(word) for line in lines if line.confidence > CERTAIN for word in WORD.findall(line.text)) < FEW:
        return []
    lines = [line for line in lines if line.confidence >= SURE and SAYS.search(line.text)
             and not HEX.fullmatch(line.text) and line.width > 0 and line.height > 0]
    blocks = _cells_beside(_rows(_blocks(_margins(lines))))
    return [text for part in _cut(blocks) for block in _in_order(part) for text in block.paragraphs()
            if re.search(r'\w', text)]


def _paragraphs(lines):
    """Lines of one piece of text. A short line ends a paragraph, and a heading stands by itself."""
    right, wide = max(line.right for line in lines), max(line.width for line in lines)
    found = [lines[0].text]
    for before, line in pairwise(lines):
        short = before.right < right - wide / 5 and not UNFINISHED.search(before.text)
        ends = short or _heads(before, line) or _heads(line, before) and SENTENCE.search(before.text)
        if before.row or line.row or STARTS.match(line.text) or ends and not line.text[0].islower():
            found.append(line.text)
        else:
            found[-1] = _joined(found[-1], line.text)
    return found


def _heads(line, other):
    """Whether a line is a few words, no sentence, in the middle above or below the other, or far in
    from where that begins."""
    return line.text[0].isupper() and len(line.text.split()) < 5 \
        and not re.search('[.,:;]', line.text) and not UNFINISHED.search(line.text) \
        and (line.x > other.x + line.height / 2 and line.right < other.right - line.height / 2
             or line.x > other.x + 3 * line.height)


def _joined(text, more):
    """A word cut at the end of a line is whole again; 'A-T' keeps its dash."""
    if re.search(r'[a-z]-$', text) and more[0].islower():
        return text[:-1] + more
    return '%s %s' % (text, more)


def _beside(a, b):
    """Whether two things stand at the same height for more than half of the lower one."""
    return min(a.bottom, b.bottom) - max(a.y, b.y) > min(a.height, b.height) / 2


def _over(a, b):
    """How much of their width two things have in common; below zero it is the white between them."""
    return min(a.right, b.right) - max(a.x, b.x)


def _left_of(a, b):
    return _beside(a, b) and _over(a, b) < min(a.height, b.height) / 2 and a.x < b.x


def _margins(lines):
    """The hour in the margin of a journal, or the mark of a point, and what stands beside it are one
    line."""
    marks = [line for line in lines if MARGIN.fullmatch(line.text)]
    lines = [line for line in lines if line not in marks]
    for mark in marks:
        entry = min((line for line in lines if _left_of(mark, line) and re.search(r'\w', line.text)
                     and line.x - mark.right < 6 * line.height), key=lambda line: line.x, default=None)
        if entry:
            lines[lines.index(entry)] = _together([mark, entry], ' ')
        else:
            lines.append(mark)
    return lines


def _together(cells, between, row=False):
    x, y = min(cell.x for cell in cells), min(cell.y for cell in cells)
    return Line(between.join(cell.text for cell in sorted(cells, key=lambda cell: cell.x)), x, y,
                max(cell.right for cell in cells) - x, max(cell.bottom for cell in cells) - y, row=row)


def _blocks(lines):
    """Lines that follow each other closely, in letters of about the same size. One that runs on under
    two that stand apart belongs to neither: the foot of a page under its columns."""
    blocks = []
    for line in sorted(lines, key=lambda line: (line.y, line.x)):
        above = [block for block in blocks if _over(block[-1], line) > 0
                 and -line.height < line.y - block[-1].bottom < line.height]
        nearest = max(above, key=lambda block: block[-1].bottom, default=None)
        if nearest and all(_over(block[-1], nearest[-1]) > 0 for block in above) \
                and max(nearest[-1].height, line.height) < 1.6 * min(nearest[-1].height, line.height):
            nearest.append(line)
        else:
            blocks.append([line])
    blocks = [part for block in blocks for part in _apart(block)]
    return [Block(block, _short(block, lines) and not _prose(block)) for block in blocks]


def _apart(lines):
    """Lines parted where the white between two is wider than it usually is here."""
    steps = [line.middle - before.middle for before, line in pairwise(lines)]
    parts = [lines[:1]]
    for step, line in zip(steps, lines[1:], strict=True):
        if len(steps) > 1 and step > 1.35 * median(steps):
            parts.append([])
        parts[-1].append(line)
    return parts


def _short(block, lines):
    """Whether the lines of a block, and those closely above and below it, are short as in a table."""
    here = Block(block)
    column = [line for line in lines if _over(here, line) > 0
              and here.y - 4 * line.height < line.y < here.bottom + 3 * line.height]
    return all(mean(len(line.text) for line in part) < CELL for part in (block, column))


def _prose(lines):
    """Narrow it can be, but a sentence that runs on begins its lines without a capital, or ends in a
    full stop."""
    later = [line.text[0].islower() for line in lines[1:]]
    return bool(later) and lines[0].text[0].isupper() \
        and (sum(later) >= len(later) * 2 / 3 or lines[-1].text.endswith('.'))


def _rows(blocks):
    """A long column takes in what stands beside it line by line."""
    def takes(row, line):
        return abs(row[0].middle - line.middle) < min(row[0].height, line.height) / 3 \
            and all(_over(cell, line) <= 0 for cell in row)

    for column in sorted(blocks, key=lambda block: -len(block.lines)):
        if column not in blocks or not column.cells or len(column.lines) < LONG:
            continue
        rows = [[line] for line in column.lines]
        others = [block for block in blocks if block is not column
                  and _over(block, column) > -APART * column.letter
                  and (block.cells or len(block.lines) >= LONG and not _prose(block.lines))]
        for other in sorted(others, key=lambda block: abs(_over(block, column))):
            places = [next((row for row in rows if takes(row, line)), None) for line in other.lines]
            if all(places):
                for row, line in zip(places, other.lines, strict=True):
                    row.append(line)
                blocks = [block for block in blocks if block is not other]
        if any(len(row) > 1 for row in rows):
            blocks = [block for block in blocks if block is not column]
            blocks.append(Block([_together(row, NEXT, row=True) if len(row) > 1 else row[0]
                                 for row in rows]))
    return blocks


def _cells_beside(blocks):
    """The other cells of a table: a name with the three lines beside it, or three names with the one
    box they share. Each belongs to what is nearest to its left and to its right."""
    cells = [block for block in blocks if block.cells]

    def nearest(cell, side):
        near = [other for other in cells if other is not cell and side(cell, other)
                and _over(cell, other) > -APART * cell.letter
                and max(cell.y, other.y) - min(cell.bottom, other.bottom) < 1.5 * cell.letter]
        near = [other for other in near if not any(_left_of(*sorted((between, other), key=lambda b: b.x))
                and abs(_over(cell, between)) < abs(_over(cell, other)) for between in near)]
        return min(near, key=lambda other: (max(cell.y, other.y) - min(cell.bottom, other.bottom) > 0,
                   abs(cell.y + cell.bottom - other.y - other.bottom)), default=None)

    def right(a, b):
        return a.x < b.x and _over(a, b) < a.letter / 2

    groups = {cell: {cell} for cell in cells}
    for cell in cells:
        for other in (nearest(cell, right), nearest(cell, lambda a, b: right(b, a))):
            if other and groups[other] is not groups[cell]:
                groups[cell] |= groups[other]
                for member in groups[other]:
                    groups[member] = groups[cell]
    joined, seen = [], set()
    for cell in cells:
        group = groups[cell]
        if id(group) in seen or len(group) == 1:
            continue
        seen.add(id(group))
        columns = []
        for member in sorted(group, key=lambda member: member.x):
            column = next((column for column in columns if _over(column[0], member) > 0), None)
            if column:
                column.append(member)
            else:
                columns.append([member])
        if sum(len(column) > 1 for column in columns) > 1 \
                or not all(_share(left, right) for left, right in pairwise(columns)):
            continue  # it cannot be told what belongs to what
        parts = [Block([line for member in sorted(column, key=lambda member: member.y)
                        for line in member.lines]) for column in columns]
        joined.append(Block([line for part in parts for line in part.lines], beside=parts))
        blocks = [block for block in blocks if block not in group]
    return blocks + joined


def _share(left, right):
    """Whether two columns stand level somewhere, or the one thing in the one stands between the things
    in the other: a label a little above its neighbour's belongs to what is under it."""
    if any(_beside(a, b) for a in left for b in right):
        return True
    one, more = sorted((left, right), key=len)
    return len(more) > 1 and min(b.y for b in more) < one[0].y < max(b.y for b in more)


def _cut(blocks):
    """The page cut where a strip of white of a line high runs across it."""
    parts, bottom = [], None
    for block in sorted(blocks, key=lambda block: block.y):
        if bottom is None or block.y - bottom > block.letter:
            parts.append([])
        parts[-1].append(block)
        bottom = max(block.bottom, bottom if bottom is not None else block.bottom)
    return parts


def _in_order(blocks):
    """A block comes after what stands above it, and after the column to its left. Two are in columns
    when somewhere a block of the one stands beside a block of the other, and no block between the two
    runs across both, as a heading does. After T. Breuel."""
    blocks = sorted(blocks, key=lambda block: (block.y, block.x))
    pairs = [(a, b) for a in blocks for b in blocks if a is not b and _left_of(a, b)]

    def before(a, b):
        if _over(a, b) > 0:
            return a.y < b.y
        if a.x > b.x:
            return False
        top, bottom = min(a.y, b.y), max(a.y, b.y)
        return any(_over(left, a) > 0 and _over(right, b) > 0
                   and _over(left, b) <= 0 and _over(right, a) <= 0 for left, right in pairs) \
            and not any(top < other.y < bottom and _over(other, a) > 0 and _over(other, b) > 0
                        for other in blocks)

    waits = {b: {a for a in blocks if a is not b and before(a, b)} for b in blocks}
    ordered = []
    while waits:
        # Slanted ones can wait for each other in a ring: then the topmost goes first.
        block = next((block for block in blocks if block in waits and not waits[block]), None) \
            or next(block for block in blocks if block in waits)
        ordered.append(block)
        del waits[block]
        for others in waits.values():
            others.discard(block)
    return ordered
