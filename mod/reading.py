"""A list the player reads line by line: the lines, and where she is. Pure.

A list starts at the top, one line per keypress, and its ends are silent: stepping past the first
or the last line gives nothing to say.
"""


class Reading:
    def __init__(self, lines):
        self.lines, self.at = lines, 0

    def line(self):
        return self.lines[self.at]

    def step(self, by):
        """The line that many further, or None when that is past an end."""
        there = self.at + by
        if not 0 <= there < len(self.lines):
            return None
        self.at = there
        return self.line()

    def end(self, last):
        """The first line, or the last."""
        self.at = len(self.lines) - 1 if last else 0
        return self.line()

    def move(self, name):
        """The line a walking command gives: 'next option', 'previous option', 'first option' or
        'last option', as keys.json names them; None past an end."""
        return {'next option': lambda: self.step(1), 'previous option': lambda: self.step(-1),
                'first option': lambda: self.end(last=False),
                'last option': lambda: self.end(last=True)}[name]()


NOT_OURS = object()  # what a key gives that the layer leaves to the game
MOVES = ('next option', 'previous option', 'first option', 'last option')
