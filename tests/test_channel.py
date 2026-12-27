"""The bridge's protocol, without a game: what a session writes, the game reads, and back."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import channel  # noqa: E402

QUERIES = {'state': lambda argument: {'screen': 'menu', 'asked': argument}}
ACTIONS = {'quit': lambda argument: 'quit asked',
           'break': lambda argument: 1 / 0}


def ask(folder, kind, name, argument=None, asked_at=100.0, answered_at=100.5):
    channel.write_request(folder, 'id-7', kind, name, argument, asked_at)
    (request,) = channel.take_requests(folder)
    channel.write_answer(folder, channel.answer(request, QUERIES, ACTIONS, answered_at))
    return channel.take_answer(folder, 'id-7')


def test_the_id_comes_back_unchanged_with_the_result(tmp_path):
    assert ask(str(tmp_path), channel.QUERY, 'state', '5') == {
        'id': 'id-7', 'ok': True, 'result': {'screen': 'menu', 'asked': '5'}}


def test_a_request_and_its_answer_are_each_read_once(tmp_path):
    ask(str(tmp_path), channel.QUERY, 'state')
    assert channel.take_requests(str(tmp_path)) == []
    assert channel.take_answer(str(tmp_path), 'id-7') is None


def test_no_answer_yet_is_none(tmp_path):
    assert channel.take_answer(str(tmp_path), 'never-asked') is None


def test_an_unknown_name_is_refused_by_name(tmp_path):
    answer = ask(str(tmp_path), channel.QUERY, 'quit')  # an action is not on the query list
    assert not answer['ok'] and 'quit' in answer['error']


def test_a_stale_action_is_refused_and_a_fresh_one_runs(tmp_path):
    late = ask(str(tmp_path), channel.ACTION, 'quit', asked_at=100.0, answered_at=160.0)
    assert not late['ok'] and 'refused' in late['error']
    assert ask(str(tmp_path), channel.ACTION, 'quit')['result'] == 'quit asked'


def test_a_query_is_never_stale(tmp_path):
    assert ask(str(tmp_path), channel.QUERY, 'state', asked_at=100.0, answered_at=9999.0)['ok']


def test_a_handler_that_breaks_becomes_an_answer_not_an_exception(tmp_path):
    answer = ask(str(tmp_path), channel.ACTION, 'break')
    assert not answer['ok'] and 'ZeroDivisionError' in answer['error']


def test_a_file_that_is_not_a_request_is_skipped_and_removed(tmp_path):
    (tmp_path / 'request-bad.json').write_text('{not json', encoding='utf-8')
    (tmp_path / 'request-half.json').write_text('{"id": "x"}', encoding='utf-8')
    channel.write_request(str(tmp_path), 'good', channel.QUERY, 'state', None, 1.0)
    assert [r['id'] for r in channel.take_requests(str(tmp_path))] == ['good']
    assert os.listdir(str(tmp_path)) == []


def test_a_request_windows_will_not_remove_yet_waits_and_is_taken_once(tmp_path):
    channel.write_request(str(tmp_path), 'held', channel.QUERY, 'state', None, 1.0)
    with open(tmp_path / 'request-held.json', encoding='utf-8'):  # as a virus scanner holds it
        assert channel.take_requests(str(tmp_path)) == []
    assert [r['id'] for r in channel.take_requests(str(tmp_path))] == ['held']
    assert channel.take_requests(str(tmp_path)) == []


def test_a_request_windows_will_not_open_yet_waits(tmp_path, monkeypatch):
    channel.write_request(str(tmp_path), 'locked', channel.QUERY, 'state', None, 1.0)

    def refuse(*args, **kwargs):
        raise PermissionError(13, 'Permission denied')

    with monkeypatch.context() as patched:
        patched.setattr('builtins.open', refuse)
        assert channel.take_requests(str(tmp_path)) == []
    assert [r['id'] for r in channel.take_requests(str(tmp_path))] == ['locked']


def test_requests_come_out_oldest_first(tmp_path):
    channel.write_request(str(tmp_path), 'a-late', channel.QUERY, 'state', None, 2.0)
    channel.write_request(str(tmp_path), 'b-early', channel.QUERY, 'state', None, 1.0)
    assert [r['id'] for r in channel.take_requests(str(tmp_path))] == ['b-early', 'a-late']
