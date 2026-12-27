"""What the layer keeps the game from doing: windows a blind player cannot see or answer, and reports to its
maker about a game that is not only his any more.
"""
import sys


def crash_dialog():
    """Report a crash to stderr instead of opening a window.

    Call this after BOC.setup(). The game's crash reporter pops up a window and waits for an
    answer; the user is blind and cannot see it, cannot dismiss it, and whatever is running hangs
    behind it. The crash itself still reaches log\\gt.log and stderr, which is where we read it.

    Patch the dialog, not the reporter around it: sentry keeps its own reference to
    send_crash_package, so replacing that attribute changes nothing.
    """
    from hex_game.util.boc_report import crash_reporter

    def pop_report_message(title, message, header, **kwargs):
        print('game crash: %s - see log\\\\gt.log for the stack' % title, file=sys.stderr,
              flush=True)
        return None

    crash_reporter.pop_report_message = pop_report_message


def bug_report():
    """Make the game's bug report do nothing: nothing of ours reaches the developer.

    F10 and Shift-Ctrl-L, and a button, all end in GameEngine.submit_bug_report, which for a player
    builds a report of a game we patched and sends it. Call this after BOC.setup().
    """
    from hex_game.gameengine import GameEngine
    GameEngine.submit_bug_report = lambda self: None


def sentry(boc):
    """Keep the game from starting sentry, so nothing from our process reaches the developer.

    BOC.setup starts sentry for every player except in the developer's own programmer mode, with
    the computer's name as the user; from then on an uncaught error is reported to Green Tree Games
    automatically, whatever the player answers about uploading logs. An error in an engine we
    patched is not his bug, and the name is not his business. The error still reaches log\\gt.log
    and stderr. BOC.setup finds the function as a global of hex_game.boc, so that is the name to
    replace.
    """
    boc.init_sentry_sdk = lambda: None


def any_screen():
    """The game does not start on a screen that Windows' scaling leaves smaller than 1200 by 768, such as
    1920 by 1080 at 150 percent, window or full screen: it asks what to do in a box NVDA does not read.
    A player who does not look needs no more of the window than that it is there."""
    from hex_game import gamedisplay
    inner = gamedisplay.Py_GameDisplay.window_size_min_p

    def window_size_min_p(self):
        inner(self)  # it also measures the screen
        return False, '', '', [0]

    gamedisplay.Py_GameDisplay.window_size_min_p = window_size_min_p
