"""The workbench's meter without a game: when does a text on the screen count as spoken."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
from workbench import was_said  # noqa: E402

HISTORY = ['1Squad/2Plt: "Move up!"', 'Turn 12', 'US']


def test_a_text_counts_as_spoken_alone_and_behind_a_name():
    assert was_said('Turn 12', HISTORY) and was_said('"Move up!"', HISTORY)
    assert not was_said('Allied Leader Round', HISTORY)


def test_a_figure_that_some_line_happens_to_hold_does_not_count():
    assert not was_said('2', HISTORY) and not was_said('12', HISTORY) and was_said('US', HISTORY)
