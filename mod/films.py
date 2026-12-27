"""Silence while a film plays: it has a voice of its own. The game puts it in a dialog and shows the text
and the choices behind it only afterwards, so what the layer has to say meanwhile waits until the film is
over or skipped. Keys of hers are still answered: F1 names the one that skips it.

Its subtitles, which every film of the game has, go to the braille display while it plays, as long as the game's
own setting for them is on.
"""
import news
import sentences
import speech
from hook import after

_film = None
_shown = None  # the subtitle that is on the display


def playing():
    return _film is not None


def tick():
    global _film
    if _film and not (_film.alive_p() and (  # its clock is None until it has begun
            _film.calc_time_elapsed_seconds() is None or _film.playing_p() or _film.paused_p())):
        _film = None
        speech.release()


def install():
    from hex_game import eventmanager, video_sprite

    def begins(film, _result, *args, **kwargs):
        global _film
        if not _film:
            news.flush()  # what happened before it is not for after it
            speech.say(sentences.TEXTS['film'])
            speech.hold()
        _film = film

    def subtitled(film, _result, *args, **kwargs):
        global _shown
        import keys
        line = film.get_curr_ClosedCaptionI()
        if line and line is not _shown and film.closed_captions_p() and not keys.reading:  # her list is on the display
            _shown = line
            speech.in_braille(' '.join(line.get_txt().split()))

    after(video_sprite.VideoSprite, '__init__', begins)
    after(video_sprite.VideoSprite, 'update_closed_captions', subtitled)
    after(eventmanager.EventManager, 'consume_event_queue', lambda manager, _result: tick())
