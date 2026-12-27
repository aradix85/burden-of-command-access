"""What the layer does once the game has set itself up, and what it puts back at the end. The same for a player,
plugin.py, and for the workbench, launch.py.

The game opens in a window of WINDOW_SIZE, the smallest it can do with. Never in full screen: NVDA can falter
when a player leaves such a game with alt tab.

user.ini in the game folder is the player's own settings file, and the game writes it from memory while it runs -
at the start of a scenario, for one. So whatever is set here lands in her file. OURS names every option the layer
sets; when the game ends each gets its old value back, and the game's own update_user_ini writes the file once
more. What the game itself sets there is the player's and stays, such as the last save, which Continue needs.
settings.py keeps her values outside the game meanwhile, so a game that dies cannot lose them.
"""
import os
import sys

import battlefield
import dialogs
import films
import images
import keys
import messages
import screens
import sentences
import settings
import silence
import speech

WINDOW_SIZE = (1200, 768)
OURS = ('fullscreen_f', 'screen_win_size_x', 'screen_win_size_y', 'warn_skip_videos_f')
_theirs = {}


def enter(options=OURS):
    """After BOC.setup, before the game's main."""
    silence.crash_dialog()
    silence.bug_report()
    silence.any_screen()
    sys.excepthook = crashed  # the game's own opens a window and sends a report to its maker

    import hex_game.config.conf as conf
    HGI = conf.HG()
    # A run that died left hers with us, and the game has read what we had set in her file.
    _theirs.update(settings.left_behind() or {option: HGI.get(HGI.get_section(option), option) for option in options})
    settings.keep(_theirs)
    HGI.set_value('fullscreen_f', False)
    HGI.set_value('screen_win_size_x', WINDOW_SIZE[0])
    HGI.set_value('screen_win_size_y', WINDOW_SIZE[1])
    # Skipping a tutorial's film would first ask why, in a Windows box that NVDA does not read.
    HGI.set_value('warn_skip_videos_f', False)

    for part in (images, films, dialogs, messages, screens, battlefield, keys):
        part.install()


def leave():
    """After the game's main."""
    speech.say(sentences.TEXTS['closing'], speech.REPLACE)  # it takes some seconds more, in silence
    give_back()


def crashed(kind, fault, trace):
    """An error the game does not get over. Left to itself it asks to close a window with the error, and stays open
    behind it, so that Steam starts no other: its own way out waits for threads that no longer end."""
    sys.__excepthook__(kind, fault, trace)
    speech.failure(*sentences.TEXTS['crashed'])
    try:
        give_back()
    finally:
        os._exit(1)


def give_back():
    """Her own settings, in the game and in her file."""
    import hex_game.config.conf as conf
    from hex_game.config.user_ini_updater import update_user_ini
    HGI = conf.HG()
    for option, value in _theirs.items():
        HGI.set(HGI.get_section(option), option, value)
    update_user_ini()
    settings.forget()
