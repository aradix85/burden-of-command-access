"""What a fight comes to in lines, without a game. What the game hands in is measured in the running game;
see reports/slagveld.md."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import films  # noqa: E402
import news  # noqa: E402
import speech  # noqa: E402

News = news.News


def test_what_changes_in_one_unit_is_one_line_and_two_of_one_name_stay_apart():
    assert news.bundle([
        News('change', '1Squad', 'orders -1', 1), News('change', 'GE Squad', 'suppression up', 2),
        News('line', None, 'GE Squad: "Halt!"'), News('change', '1Squad', 'suppression +3', 1),
        News('change', 'GE Squad', 'bolster up', 3)]) == [
            '1Squad: orders -1, suppression +3', 'GE Squad: suppression up', 'GE Squad: "Halt!"', 'GE Squad: bolster up']


def test_a_shot_is_one_line_with_what_it_was_fired_under_whichever_part_comes_first():
    shot = News('shot', 'GE MG42', 'FROM ABOVE', ('gun', 'men'), ('shoot', '2Squad'))
    order = News('fire', 'GE MG42', None, ('gun', 'men'), ('shoot', '2Squad'))
    assert news.bundle([shot, order]) == news.bundle([order, shot]) == ['GE MG42: fires at 2Squad, FROM ABOVE']
    assert news.bundle([order]) == ['GE MG42: fires at 2Squad']
    assert news.bundle([shot, order, shot, order]) == ['GE MG42: fires at 2Squad, FROM ABOVE'] * 2


def test_two_who_fire_at_one_target_are_both_named_and_so_is_who_fires_back():
    assert news.bundle([
        News('shot', 'GE MG42', 'FROM ABOVE', ('gun', 'men'), ('shoot', '2Squad')),
        News('fire', 'GE MG42', None, ('gun', 'men'), ('shoot', '2Squad')),
        News('fire', 'GE Squad', None, ('others', 'men'), ('shoot', '2Squad')),
        News('shot', '2Squad', 'EXPOSED!', ('men', 'gun'), ('shoot', 'GE MG42'))]) == [
            'GE MG42: fires at 2Squad, FROM ABOVE', 'GE Squad: fires at 2Squad', '2Squad: fires at GE MG42, EXPOSED!']


def test_a_hidden_shooter_is_not_named_and_an_assault_is_no_shot():
    assert news.bundle([News('shot', None, 'SURPRISED', ('gun', 'men'), ('shoot', '2Squad'))]) == [
        '2Squad: is fired at, SURPRISED']
    assert news.bundle([News('shot', '2Squad', 'FLANKED', ('men', 'gun'), ('assault', 'GE MG42'))]) == [
        '2Squad: assaults GE MG42, FLANKED']


def test_an_enemy_that_turns_to_fire_is_only_said_to_fire_but_not_one_that_turns_afterwards():
    turn = News('turn', 'GE MG42', 'faces north', 'gun')
    order = News('fire', 'GE MG42', None, ('gun', 'men'), ('shoot', '2Squad'))
    assert news.bundle([turn, order]) == ['GE MG42: fires at 2Squad']
    assert news.bundle([order, turn]) == ['GE MG42: fires at 2Squad', 'GE MG42: faces north']


def test_a_walk_or_a_retreat_is_one_line_from_its_first_hex_to_its_last():
    steps = [((5, 0), (5, 1)), ((5, 1), (5, 2)), ((5, 2), (5, 3))]
    assert news.bundle([News('walk', 'GE Panther D', '%d hexes north of 1Squad' % left, 'tank', ('move', *step))
                        for left, step in zip((5, 4, 3), steps, strict=True)]) == [
        'GE Panther D: moves 3 hexes, now 3 hexes north of 1Squad']
    assert news.bundle([News('walk', '1Squad', None, 'men', ('retreat', *step)) for step in steps]) == [
        '1Squad: retreats 3 hexes south']


def test_a_barrage_is_one_line_with_every_place_once():
    lands = [News('barrage', '', place, 'plan', 'artillery lands') for place in ('here', 'there', 'here')]
    assert news.bundle(lands) == ['artillery lands, here, there']
    assert news.bundle([News('barrage', 'Mortar', 'here', 'plan', 'smoke lands')]) == ['Mortar: smoke lands, here']


def test_an_enemy_first_seen_as_a_cloud_and_then_known_is_one_enemy():
    assert news.bundle([News('seen', 'uncertain enemy', 'north of 1Squad', 1), News('seen', 'GE Squad', 'north of 1Squad', 1)]) \
        == ['in sight: GE Squad north of 1Squad']


def test_what_comes_into_sight_together_is_one_line_each_with_its_place():
    assert news.bundle([News('seen', 'GE Squad', '2 hexes south of 1Squad', 1), News('seen', 'uncertain enemy', '', 2)]) \
        == ['in sight: GE Squad 2 hexes south of 1Squad, uncertain enemy']


def test_twenty_arrows_without_a_word_are_said_once():
    assert news.bundle([News('once', None, 'arrows on the map', 'arrows')] * 20) == ['arrows on the map']


@pytest.fixture
def clock(monkeypatch):
    now = [0.0]
    recorder = speech.Recorder()
    monkeypatch.setattr(speech, '_client', recorder)
    monkeypatch.setattr(speech, '_held', None)
    monkeypatch.setattr(news.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(news, '_waiting', [])

    def after(seconds):
        now[0] += seconds
        news.tick()
        return recorder.spoken
    return after


def test_it_speaks_after_a_short_quiet_and_a_walk_waits_for_its_next_step(clock):
    news.add('change', '1Squad', 'orders -1')
    assert clock(0.5) == []
    news.add('change', '1Squad', 'suppression +3')
    assert clock(0.5) == [] and clock(0.2) == ['1Squad: orders -1, suppression +3']
    news.add('walk', '1Squad', None, None, ('move', (5, 0), (5, 1)))
    assert len(clock(1.5)) == 1 and clock(0.4)[1:] == ['1Squad: moves 1 hex south']


def test_a_fight_without_a_pause_is_not_kept_waiting(clock):
    for _ in range(9):
        news.add('change', '1Squad', 'suppression +1')
        spoken = clock(0.5)
    assert len(spoken) == 1


def test_during_a_film_what_is_no_answer_waits_and_comes_in_its_order(clock):
    speech.hold()
    speech.say('The story.')
    speech.say('1. Go on.')
    speech.say('f1 which keys work here', speech.REPLACE)
    assert speech._client.spoken == ['f1 which keys work here']
    speech.release()
    assert speech._client.spoken[1:] == ['The story.', '1. Go on.']


def test_a_film_ends_when_it_is_skipped_or_has_run_out_but_not_before_it_begins_or_while_it_is_paused(
        clock, monkeypatch):
    class Film:
        alive, elapsed, paused = True, None, False

        def alive_p(self):
            return self.alive

        def calc_time_elapsed_seconds(self):
            return self.elapsed

        def playing_p(self):
            return self.elapsed is not None and self.elapsed < 10

        def paused_p(self):
            return self.paused

    for how in ({'elapsed': 11}, {'alive': False}):
        film = Film()
        monkeypatch.setattr(films, '_film', film)
        speech.hold()
        speech.say('The story.')
        for so_far in ({}, {'elapsed': 5}, {'elapsed': 11, 'paused': True}, {'elapsed': 5, 'paused': False}):
            vars(film).update(so_far)
            films.tick()
            assert films.playing()
        vars(film).update(how)
        films.tick()
        assert not films.playing()
    assert speech._client.spoken == ['The story.'] * 2
