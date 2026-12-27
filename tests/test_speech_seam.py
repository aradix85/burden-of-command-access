"""The NVDA seam, checked without a sound card.

A recorder stands in for the NVDA client, so what runs here is the real `output`, `say` and
`failure` rather than a stand-in for them. The audible cases live in tools/hear_speech.py, which
talks and is run by hand.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import speech  # noqa: E402


@pytest.fixture
def heard():
    """A recorder in place of the NVDA client and an empty history, put back afterwards."""
    recorder = speech.Recorder()
    previous = speech._client
    speech._client = recorder
    speech.history.clear()
    yield recorder
    speech._client = previous


class Deaf(speech.Recorder):
    def nvdaController_speakText(self, text):
        raise OSError('no NVDA')


def test_what_was_said_can_be_read_back_even_if_nvda_never_took_it(heard):
    speech._client = Deaf()
    with pytest.raises(OSError):
        speech.output('enemy spotted')
    assert list(speech.history) == ['enemy spotted']


def test_the_history_is_a_ring_of_fifty(heard):
    for number in range(60):
        speech.output('line %d' % number, speech.QUEUE)
    assert len(speech.history) == 50
    assert speech.history[0] == 'line 10'


def test_without_the_dll_the_seam_stays_silent(heard, monkeypatch):
    monkeypatch.setattr(speech, '_client', None)
    monkeypatch.setattr(speech, 'DLL', os.path.join('no', 'such', 'client.dll'))
    speech.output('nobody hears this')
    assert not speech.nvda_running()
    assert list(speech.history) == ['nobody hears this']


def test_a_muted_seam_keeps_the_line_and_leaves_nvda_alone(heard, monkeypatch):
    monkeypatch.setattr(speech, 'muted', True)
    speech.output('Turn 2', speech.REPLACE)
    assert list(speech.history) == ['Turn 2']
    assert (heard.spoken, heard.brailled, heard.cancels) == ([], [], 0)


def test_stopping_speech_reaches_nvda_only_when_the_seam_is_not_muted(heard, monkeypatch):
    speech.silence()
    assert heard.cancels == 1
    monkeypatch.setattr(speech, 'muted', True)
    speech.silence()
    assert heard.cancels == 1


def test_say_never_raises_inside_the_game_loop(heard, capsys):
    speech._client = Deaf()
    speech.say('incoming')
    assert 'incoming' in capsys.readouterr().err


def test_speech_and_braille_carry_the_same_text(heard):
    speech.output('three beacons, two of them lit')
    assert heard.spoken == ['three beacons, two of them lit']
    assert heard.brailled == ['three beacons, two of them lit']


def test_a_different_braille_text_is_possible_because_it_is_the_exception(heard):
    speech.output('the ridge north of Hill 213', braille='ridge N of Hill 213')
    assert heard.spoken == ['the ridge north of Hill 213']
    assert heard.brailled == ['ridge N of Hill 213']


def test_replace_silences_first_and_queue_does_not(heard):
    speech.output('first', speech.REPLACE)
    assert heard.cancels == 1
    speech.output('second', speech.QUEUE)
    assert heard.cancels == 1


def test_unknown_mode_is_refused(heard):
    with pytest.raises(ValueError):
        speech.output('anything', 'shout')


def test_failure_survives_nvda_being_unreachable(capsys):
    """The one place allowed to swallow: an exit carrying a failure must not lose it.

    An exit that raises while carrying a failure loses the failure it was carrying. So the
    sentence goes to stderr first, which cannot fall over, and only then to NVDA.
    """
    previous = speech._client
    speech._client = Deaf()
    try:
        sentence = speech.failure('the map', 'it broke', 'press the key again')
    finally:
        speech._client = previous

    assert sentence == 'the map: it broke, press the key again'
    assert sentence in capsys.readouterr().err
