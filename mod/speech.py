"""Thin seam to NVDA. Everything the user needs to hear passes through here.

Two functions: `output` says something, `failure` says something went wrong. That is the whole
layer, and it is meant to stay that way.

Two modes:
  REPLACE - silence anything speaking and speak. For an answer to a keystroke.
  QUEUE   - join the back of the line. For a run of lines that belong together.

Deliberately no interrupt-and-resume: the game is turn based, so nothing arrives that is
allowed to cut across the user's reading.

Braille always goes with it. There is no call here that only speaks, because that is exactly
how the Fallout 4 mod lost its braille display, and the Skyrim Access mod never calls
brailleMessage at all. One omission in one place is enough to lose a whole channel. A braille
text that differs from the speech is allowed but is the exception, and needs a reason at the
call site; a shorter wording of the same sentence is not one.

**Nothing speaks when there is nothing to say.** A keystroke that turns up an empty list stays
quiet - decided 16 September 2026 - and there is no wrapper here that checks whether a handler
produced anything. Only a real fault speaks, through `failure`. A sentence at every empty result
is noise the user hears again on every list, and the wrapper that used to do it established
nothing: it could not tell an answer from anything else that happened to be speaking.

**Whatever was said is kept.** `history` is a ring of the last fifty lines, filled before NVDA is
called: a line NVDA never took is still in it. The bridge and the measurements read it; the player
has no keys for it, by the owner's choice.

The client is a module attribute and is built on first use, so a test can put a recorder in its
place and this file imports on a machine with no NVDA. That one indirection is all the seam has.
If the DLL is not there the seam stays silent: a player without NVDA still has a game.

The DLL can do more than this seam uses. nvdaController_speakSsml takes a symbol level and a
priority - NORMAL 0, NEXT 1, NOW 2 - and setOnSsmlMarkReachedCallback reports back where the
speech is. See nvdaController.h next to this file. Two measured facts before building on it:
passing speakSsml's fourth parameter, asynchronous, as false blocks until the speech finishes and
then returns error 1223; and NEXT can discard speech that is already waiting rather than merely
overtaking it - which is why no layer in this family offers it.
"""
import collections
import ctypes
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DLL = os.path.join(HERE, 'nvda', 'nvdaControllerClient.dll')
REPLACE, QUEUE = 'replace', 'queue'

history = collections.deque(maxlen=50)
# A workbench game runs behind whatever the owner is reading, and NVDA speaks whichever window is
# in front. Muted, a line still enters the history, which is what a measurement reads.
muted = False
_held = None  # lines that wait until a film is over, or None
wording = str  # how a text of the game is said: messages.py puts names in it in full

_client = None


def client():
    """The NVDA client, or None when the DLL is not there."""
    global _client
    if _client is None and os.path.isfile(DLL):
        _client = ctypes.windll.LoadLibrary(DLL)
    return _client


class Recorder:
    """A stand-in client that keeps what it was given. For tests and for the probes."""

    def __init__(self):
        self.spoken = []
        self.brailled = []
        self.cancels = 0

    def nvdaController_testIfRunning(self):
        return 0

    def nvdaController_speakText(self, text):
        self.spoken.append(text.value)
        return 0

    def nvdaController_brailleMessage(self, text):
        self.brailled.append(text.value)
        return 0

    def nvdaController_cancelSpeech(self):
        self.cancels += 1
        return 0


def nvda_running():
    return client() is not None and client().nvdaController_testIfRunning() == 0


def silence():
    if not muted and client() is not None:
        client().nvdaController_cancelSpeech()


def output(text, mode=REPLACE, braille=None):
    """Speak, and write to the braille display in the same breath.

    braille=None means the same text, which is what almost every call wants: the user reads
    braille and listens at once, so two forms that can drift apart are two forms that can no
    longer be checked against each other.
    """
    if mode not in (REPLACE, QUEUE):
        raise ValueError('unknown mode: %r' % mode)
    text = wording(text).replace('\u2022', '')  # the game's bullets, read out as a word
    history.append(text)
    print('[SAID]', text, file=sys.stderr, flush=True)
    if muted or client() is None:
        return
    if mode == REPLACE:
        silence()

    error = client().nvdaController_speakText(ctypes.c_wchar_p(text))
    if error:
        raise OSError('NVDA returned error code %d on speech' % error)

    error = client().nvdaController_brailleMessage(
        ctypes.c_wchar_p(text if braille is None else braille))
    if error:
        raise OSError('NVDA returned error code %d on braille' % error)


def in_braille(text):
    """For the subtitles of a film: the display only, because speech would talk through the voice in it."""
    print('[BRAILLE]', text, file=sys.stderr, flush=True)
    if not muted and client() is not None:
        client().nvdaController_brailleMessage(ctypes.c_wchar_p(text))


def hold():
    """From now on what joins the queue waits; an answer to a key does not."""
    global _held
    _held = []


def release():
    global _held
    held, _held = _held, None
    for text in held or ():
        say(text)


def say(text, mode=QUEUE):
    """Speak from inside the game loop, where an exception would take the game down with it.

    The one place game-side code speaks through. What NVDA refused goes to stderr; the line itself
    is already in the history.
    """
    if _held is not None and mode == QUEUE:
        _held.append(text)
        return
    try:
        output(text, mode)
    except Exception as trouble:
        print('not spoken: %r (%s)' % (text, trouble), file=sys.stderr, flush=True)


def failure(where, what, remedy, mode=REPLACE):
    """The exit for a failure: one sentence carrying where, what, and what to do now.

    No error code, no path, no exclamation mark without words. A player cannot act on an offset
    or a traceback, and a tester who hears nothing cannot report anything at all.

    This is the one place in the seam that is allowed to swallow, and the reason is the rule
    itself. Everywhere else an exception breaks where it happens, but an exit that raises while
    carrying a failure loses that failure. So the sentence goes to stderr first, which cannot
    fail, and only then to NVDA. It returns the sentence, so a caller can raise with the same
    words the player just heard.
    """
    sentence = '%s: %s, %s' % (where, what, remedy)
    print(sentence, file=sys.stderr, flush=True)
    try:
        output(sentence, mode)
    except Exception as trouble:
        print('that sentence did not reach NVDA: %s' % trouble, file=sys.stderr, flush=True)
    return sentence
