"""What is written on the game's pictures: the pages of the field manual, the papers between two
scenarios, the pictures of the stories and their typed captions. The game has those as images only.
OCRia-nano reads them, in the folder ocria beside this file, and layout.py puts what it found in
reading order.

A page takes one to three seconds, so reading runs in a thread of its own and the game goes on
meanwhile. An image is a path, or a surface of the game when it gives no path. What was read of a
path is kept until the game ends, of a surface as long as the game itself keeps that: the stories
have hundreds.
"""
import collections
import functools
import io
import os
import queue
import sys
import threading
import traceback
import weakref

import layout
import sentences
from hook import after, faults

OCRIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ocria')
UNREADABLE = [sentences.TEXTS['unreadable']]  # what stands for a picture that failed
of_path, of_surface ={}, weakref.WeakKeyDictionary()  # its paragraphs, None until it is read
_work = queue.LifoQueue()    # what she has in front of her now goes before what she left behind
_done = collections.deque()  # (whom to tell, paragraphs)
_thread = None


def _known(image):
    return of_path if isinstance(image, str) else of_surface


def paragraphs(image):
    """What is written there, [] when that is nothing, None while it is not known yet."""
    known = _known(image)
    if image not in known:
        known[image] = None
        _ask(image, None)
    return known[image]


def when_read(image, tell):
    """tell(paragraphs) at the first frame of the game at which they are known."""
    _ask(image, tell)


def tick():
    """Once per frame, on the game's own thread."""
    while _done:
        tell, found = _done.popleft()
        tell(found)


def _ask(image, tell):
    global _thread
    if not _thread:
        _thread = threading.Thread(target=_read_all, daemon=True)
        _thread.start()
    _work.put((image, tell))


def _read_all():
    while True:
        image, tell = _work.get()
        known = _known(image)
        found = known.get(image)
        if found is None:
            try:
                found = _read(image)
            except BaseException as trouble:  # a panic in the recogniser is not an Exception
                traceback.print_exc()
                faults.append(('images', str(image), '%s: %s' % (type(trouble).__name__, trouble)))
                found = UNREADABLE
            known[image] = found
        if tell:
            _done.append((tell, found))
        del image, tell  # waiting for the next one must not keep this one alive


@functools.cache
def _reader():
    os.environ['LITEPARSE_MODEL_DIR'] = OCRIA
    sys.path.append(OCRIA)
    from liteparse import LiteParse
    return LiteParse(ocr_backend='ocria-nano', quiet=True)


def _read(image):
    """Written anew on the way, without the size in print some files carry: the recogniser goes by
    that, and shrinks a page of 600 dots per inch to a stamp before it looks. As a bitmap, because
    pygame holds up the game while it writes, and packing a large page as PNG takes it six seconds."""
    import pygame
    surface = pygame.image.load(image) if isinstance(image, str) else image
    bitmap = io.BytesIO()
    pygame.image.save(surface, bitmap, '.bmp')
    (page,) = _reader().parse(bitmap.getvalue()).pages
    return layout.paragraphs((line.text, line.x, line.y, line.width, line.height, line.confidence)
                             for line in page.text_items)


def install():
    from hex_game import eventmanager
    after(eventmanager.EventManager, 'consume_event_queue', lambda manager, _result: tick())
