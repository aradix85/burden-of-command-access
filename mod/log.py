"""The file a player can add when she reports a problem: what the game writes about itself, the keys the
layer took, what it said, and its own faults. It goes to a public place, so who she is stays out of it: the
names of her Windows account and her computer, and what the game knows her by at Steam. Pure.
"""
import logging
import os
import re
import socket

FOLDER = os.path.join(os.environ['LOCALAPPDATA'], 'boc-access')  # what is ours outside the mod
SHE = 'player'
_called = re.compile(r'(?:Steam Persona|user_id|Discord): (?!None\b)(.*\S)')  # where the game says who plays
_folder = re.compile(r'([\\/]Users[\\/]+)[^\\/\r\n\'"]+', re.IGNORECASE)  # can have an old name, or a shortened one


def hers():
    """What her machine calls her. The variable for the computer ends after fifteen characters."""
    return os.environ.get('USERNAME'), os.environ.get('COMPUTERNAME'), socket.gethostname()


class Log:
    """In place of stdout and stderr: writes on, without her names."""
    encoding = 'utf-8'

    def __init__(self, file, names=None):
        self.file, self.names = file, set()
        self.leave_out(hers() if names is None else names)

    def leave_out(self, names):
        """From here on, as whole words: who is called Al keeps the small arms."""
        self.names.update(filter(None, names))
        longest_first = sorted(self.names, key=len, reverse=True)
        self.named = re.compile(r'(?<!\w)(?:%s)(?!\w)' % '|'.join(map(re.escape, longest_first)), re.IGNORECASE)

    def write(self, text):
        if called := _called.findall(text):  # her name at Steam comes back in other lines, such as her achievements
            self.leave_out(called)
        return self.file.write(self.named.sub(SHE, _folder.sub(r'\1' + SHE, text)))

    def flush(self):
        self.file.flush()

    def isatty(self):
        return False


def take_in(log):
    """What the game logs goes on into this log. It set that up before the layer was let in, and from Steam it has
    no console to write to: then every line it logs would end in a fault."""
    for handler in map(logging.getHandlerByName, logging.getHandlerNames()):
        if type(handler) is logging.StreamHandler:  # the game's own files are a kind of these, and stay
            handler.setStream(log)


def open_in(folder):
    """A new log. The one before it stays beside it: who starts again after a crash keeps what it said."""
    os.makedirs(folder, exist_ok=True)
    if os.path.isfile(os.path.join(folder, 'log.txt')):
        os.replace(os.path.join(folder, 'log.txt'), os.path.join(folder, 'log before.txt'))
    return Log(open(os.path.join(folder, 'log.txt'), 'w', encoding='utf-8', errors='replace', buffering=1))
