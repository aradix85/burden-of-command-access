"""The bridge's protocol: a request is a file, the answer is a file with the same id.

Pure: no game, no threads. Both ends use it - the session through tools\\bridge.py, the game through
bridge.py - so the two cannot drift apart.

A request is a query or an action. A query only reads and is always answered. An action changes
something in the game, so it is refused once it is older than STALE_S seconds: a request the
game finds lying there after a start or a load was meant for a moment that has passed.

The id comes back unchanged. No answer means unknown, not no: do not send it again, read back.
An accepted action is not a succeeded one; ask afterwards.
"""
import json
import os

FOLDER = os.path.join(os.environ['TEMP'], 'boc', 'bridge')
QUERY, ACTION = 'query', 'action'
STALE_S = 10


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.part', 'w', encoding='utf-8') as f:
        json.dump(data, f, default=repr)
    os.replace(path + '.part', path)  # a reader never sees half a file


def write_request(folder, request_id, kind, name, argument, now):
    _write(os.path.join(folder, 'request-%s.json' % request_id),
           {'id': request_id, 'kind': kind, 'name': name, 'argument': argument, 'time': now})


def take_requests(folder):
    """Every waiting request, oldest first; each file is removed as it is read. A file that is
    not a request is removed and skipped: it came from outside and must not stop the reader. A
    file Windows will not open or remove yet, while a scanner holds it, waits for the next round:
    taken only once it is gone, so no request is carried out twice."""
    if not os.path.isdir(folder):
        return []
    found = []
    for name in sorted(os.listdir(folder)):
        if name.startswith('request-') and name.endswith('.json'):
            path = os.path.join(folder, name)
            try:
                with open(path, encoding='utf-8') as f:
                    text = f.read()
                os.remove(path)
            except PermissionError:
                continue
            try:
                request = json.loads(text)
                found.append({key: request[key] for key in ('id', 'kind', 'name', 'argument', 'time')})
            except (ValueError, KeyError, TypeError):
                continue
    return sorted(found, key=lambda request: request['time'])


def write_answer(folder, answer):
    _write(os.path.join(folder, 'answer-%s.json' % answer['id']), answer)


def take_answer(folder, request_id):
    """The answer to that request, or None while there is none."""
    path = os.path.join(folder, 'answer-%s.json' % request_id)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding='utf-8') as f:
            answer = json.load(f)
        os.remove(path)
    except PermissionError:  # Windows, while the writer is still putting the file in place
        return None
    return answer


def answer(request, queries, actions, now):
    """Carry out one request against the two whitelists and return the answer to write.

    This runs inside the game on what came from outside it, so nothing here may raise: a refusal
    and a handler that broke both come back as an answer that says so.
    """
    reply = {'id': request['id'], 'ok': False}
    known = queries if request['kind'] == QUERY else actions if request['kind'] == ACTION else {}
    handler = known.get(request['name'])
    if handler is None:
        reply['error'] = 'no %s is called %s' % (request['kind'], request['name'])
    elif request['kind'] == ACTION and now - request['time'] > STALE_S:
        reply['error'] = 'refused: this action was asked %d seconds ago' % (now - request['time'])
    else:
        try:
            reply['result'] = handler(request['argument'])
            reply['ok'] = True
        except Exception as trouble:
            reply['error'] = '%s: %s' % (type(trouble).__name__, trouble)
    return reply
