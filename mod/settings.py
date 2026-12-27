"""Keep the player's own settings safe while the launcher changes some of them. Pure: no game.

user.ini in the game folder is the player's file, and the game writes it from memory while it
runs, so what the launcher sets lands in it. Before changing anything the launcher keeps her values
in a file of our own; when the game ends they go back and the file is removed. If the game dies
before that, the file is still there, and the next start - or the bridge, when it quits a game it
started - puts her values back from it.
"""
import configparser
import json
import os

from log import FOLDER

KEPT = os.path.join(FOLDER, 'settings_before_launch.json')


def options(user_ini):
    """The name of every option in the player's file."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(user_ini)
    return [option for section in parser.sections() for option in parser.options(section)]


def keep(values, kept=KEPT):
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    with open(kept, 'w', encoding='utf-8') as f:
        json.dump(values, f)


def left_behind(kept=KEPT):
    """The values a run that died left with us, or None. They are kept before anything is changed, so a file that
    was cut off halfway, as by a power cut, has nothing to give back."""
    try:
        with open(kept, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return None


def forget(kept=KEPT):
    if os.path.isfile(kept):  # a layer that never came to setting anything kept nothing
        os.remove(kept)


def put_back(user_ini, kept=KEPT):
    """Write the kept values into user.ini and drop the file. False when nothing was kept."""
    values = left_behind(kept)
    if values is None:
        return False
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(user_ini)
    for option, value in values.items():
        for section in parser.sections():  # an update of the game can have taken the option away
            if parser.has_option(section, option):
                parser.set(section, option, value)
    with open(user_ini, 'w') as f:
        parser.write(f)
    forget(kept)
    return True
