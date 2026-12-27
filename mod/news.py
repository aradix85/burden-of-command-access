"""What happens on the battlefield, bundled: a fight gives a line per unit and per point of anything, all
within a second or two. messages.py hands it in as it comes, and after a short quiet it is spoken in fewer
lines: what changed in one unit is one line, what comes into sight together is one, a shot goes with the
circumstances it was fired under, and a walk of several hexes is one step. Nothing is left out but that an
enemy turns to where he then fires.

Pure but for the clock: `bundle` makes the lines and is what the tests look at.
"""
import collections
import time

import sentences
import speech
from hexes import where

TEXTS = sentences.TEXTS
QUIET_S, WALKING_S, AT_MOST_S = 0.6, 1.8, 4.0  # a walk goes a hex at a time, with a pause between

News = collections.namedtuple('News', 'kind who text key more', defaults=(None, None))
_waiting = []
_since = _last = 0.0


def add(kind, who, text, key=None, more=None):
    """kind:
    'line'     spoken as it is; 'once' the same, but once however often it comes
    'change'   of the unit key, called who
    'seen'     the unit key came into sight, text says where
    'shot'     from key[0] at key[1], with the circumstances in text; who fires, None when he is hidden, and
               more is the action and the other's name
    'fire'     the same shot as the order for it, which comes without circumstances
    'walk'     of key, more is the action, from where and to where; text says where an enemy then is
    'turn'     of key, which way it now faces
    'barrage'  of the plan key, text is where it lands, more the word for it, who fires when that is seen
    """
    global _since, _last
    _last = time.monotonic()
    if not _waiting:
        _since = _last
    _waiting.append(News(kind, who, text, key or who, more))


def flush():
    """Speak what is waiting: before anything that is spoken at once, and when it has become quiet."""
    waiting, _waiting[:] = _waiting[:], []
    for line in bundle(waiting):
        speech.say(line)


def tick():
    now = time.monotonic()
    if _waiting and (now - _last > (WALKING_S if _waiting[-1].kind == 'walk' else QUIET_S) or now - _since > AT_MOST_S):
        flush()


def bundle(waiting):
    """The lines, each where its first part came."""
    lines = []  # one dict per line: the News it began with, and its texts by what they are about

    def last(key, *kinds):
        return next((line for line in reversed(lines) if line['kind'] in kinds and line['key'] == key), None)

    for number, news in enumerate(waiting):
        kind, key = news.kind, 'all' if news.kind == 'seen' else news.key
        if kind == 'turn' and any(later.kind == 'fire' and later.key[0] is key for later in waiting[number:]):
            continue  # it only turned to where it then fires
        same = None
        if kind == 'fire':  # the circumstances mostly come just before the order, and else just after it
            same = last(key, 'shot')
        elif kind == 'shot':
            same = last(key, 'fire')
        elif kind not in ('line', 'turn'):
            same = last(key, kind)
        if not same or same.get('whole'):
            lines.append({**news._asdict(), 'key': key, 'texts': {}, 'steps': 0})
            same = lines[-1]
        elif kind in ('shot', 'fire'):
            same['whole'] = True  # the next of these two is another shot
        same['steps'] += 1
        if kind == 'walk':
            same['more'] = news.more[0], same['more'][1], news.more[2]
        about = {'seen': news.key, 'walk': 'now', 'once': 'once', 'barrage': news.text}.get(kind, len(same['texts']))
        same['texts'][about] = ' '.join(filter(None, (news.who, news.text))) if kind == 'seen' else news.text
    return [_spoken(**line) for line in lines]


def _spoken(kind, who, texts, more, steps, **_rest):
    words = ', '.join(filter(None, texts.values()))
    if kind == 'seen':
        return TEXTS['in_sight_now'] % words
    if kind in ('shot', 'fire'):
        action, other = more
        does = sentences.said_by(who, TEXTS['actions'][action] % other) if who \
            else sentences.said_by(other, TEXTS['fired_at'])
        return ', '.join(filter(None, (does, words)))
    if kind == 'walk':  # hers: which way; the enemy's: how far, and where that brings him
        action, start, end = more
        return sentences.said_by(who, '%s, %s' % (sentences.counted(action, steps), TEXTS['now_at'] % words) if words
                                 else '%s %s' % (TEXTS['actions'][action], where(start, end)))
    if kind == 'barrage':
        return sentences.said_by(who, ', '.join((more, words)))
    return sentences.said_by(who, words)
