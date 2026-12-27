"""Reading the pictures beside the game: who asks gets nothing yet, and is told later, on the thread
that ticks. The recogniser itself is stood in for; what it reads is measured, see reports/spel.md."""
import collections
import os
import queue
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import hook  # noqa: E402
import images  # noqa: E402


@pytest.fixture
def reader(monkeypatch):
    """Reads an image only once it is allowed to."""
    allowed = threading.Event()
    read = []

    def _read(image):
        allowed.wait(5)
        read.append(image)
        if image == 'broken':
            raise OSError('no such file')
        return ['text of %s' % image]

    monkeypatch.setattr(images, '_read', _read)
    monkeypatch.setattr(images, 'of_path', {})
    monkeypatch.setattr(images, '_done', collections.deque())
    monkeypatch.setattr(images, '_work', queue.LifoQueue())
    monkeypatch.setattr(images, '_thread', None)
    allowed.read = read
    return allowed


def ticked_until(done):
    for _ in range(500):
        images.tick()
        if done():
            return
        time.sleep(0.01)
    raise AssertionError('nothing came')


def test_an_image_is_unknown_until_it_is_read_and_is_read_once(reader):
    heard = []
    images.when_read('a page', heard.append)
    images.when_read('a page', heard.append)
    images.tick()
    assert images.paragraphs('a page') is None and not heard
    reader.set()
    ticked_until(lambda: heard)
    assert heard == [['text of a page']] * 2
    assert images.paragraphs('a page') == ['text of a page'] and reader.read == ['a page']
    images.tick()
    assert len(heard) == 2


def test_an_image_that_cannot_be_read_says_so_and_the_next_one_is_read(reader, monkeypatch):
    monkeypatch.setattr(hook, 'faults', faults := [])
    monkeypatch.setattr(images, 'faults', faults)
    reader.set()
    heard = []
    images.when_read('broken', heard.append)
    images.when_read('a page', heard.append)
    ticked_until(lambda: len(heard) == 2)
    assert [images.sentences.TEXTS['unreadable']] in heard and ['text of a page'] in heard
    assert [fault[1] for fault in faults] == ['broken']


class Surface:
    """A picture the game hands over without a path."""

    def __str__(self):
        return 'a surface'


def test_what_was_read_of_a_picture_of_the_game_goes_when_the_game_lets_it_go(reader):
    reader.set()
    heard, surface = [], Surface()
    images.when_read(surface, heard.append)
    ticked_until(lambda: heard)
    assert heard == [['text of a surface']] == [images.paragraphs(surface)]
    del surface
    reader.read.clear()
    assert not images.of_surface
