"""That a log a player puts in public does not say who she is."""
import io
import logging
import logging.handlers
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import log  # noqa: E402


def test_her_names_stay_out_of_the_log_and_the_rest_stays_in():
    file = io.StringIO()
    writer = log.Log(file, names=('Anna', 'LAPTOP-7'))
    writer.write('File "C:\\Users\\anna\\mods\\keys.py", line 5\n')
    writer.write('[INFO]  Launched by user_id: annie_at_home\n[INFO]  Steam Persona: Blue Fox (7)\n')
    writer.write("on laptop-7: KeyError\n[INFO]  Blue Fox (7)'s Achievements Status -\n")
    assert file.getvalue() == (
        'File "C:\\Users\\player\\mods\\keys.py", line 5\n[INFO]  Launched by user_id: player\n'
        "[INFO]  Steam Persona: player\non player: KeyError\n[INFO]  player's Achievements Status -\n")


@pytest.mark.parametrize('line, left', [
    ('CONFIGDIR=C:\\Users\\ANNABE~1\\AppData', 'CONFIGDIR=C:\\Users\\player\\AppData'),
    ("'C:\\\\Users\\\\Old Name\\\\saves'", "'C:\\\\Users\\\\player\\\\saves'"),
    ('Small arms, Al', 'Small arms, player'),
    ('Launched by user_id: None, None left', 'Launched by user_id: None, None left')])
def test_a_name_goes_as_a_whole_word_and_a_folder_of_hers_whatever_it_is_called(line, left):
    file = io.StringIO()
    log.Log(file, names=('Al', None)).write(line)
    assert file.getvalue() == left


def test_the_file_is_written_anew_at_every_start_and_the_one_before_it_stays(tmp_path):
    for line in ('first', 'second', 'third'):
        writer = log.open_in(tmp_path / 'boc-access')
        writer.write(line)
        writer.file.close()
    assert (tmp_path / 'boc-access' / 'log.txt').read_text(encoding='utf-8') == 'third'
    assert (tmp_path / 'boc-access' / 'log before.txt').read_text(encoding='utf-8') == 'second'


def test_what_the_game_logs_comes_along_also_where_it_had_nothing_to_write_to(tmp_path, monkeypatch):
    """As from Steam: no console, and a file of the game's own that is left alone."""
    console, own = logging.StreamHandler(), logging.handlers.RotatingFileHandler(tmp_path / 'gt.log', delay=True)
    console.stream = None
    console.name, own.name = 'the console', 'the file'
    file = io.StringIO()
    log.take_in(log.Log(file, names=('Anna',)))
    for handler in (console, own):
        handler.handle(logging.makeLogRecord({'msg': 'anna starts'}))
        handler.close()
    assert file.getvalue() == 'player starts\n'
    assert (tmp_path / 'gt.log').read_text() == 'anna starts\n'
