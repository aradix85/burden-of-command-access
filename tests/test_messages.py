"""What counts as news on the map and what a unit may be called, without a game. That the hooks catch
what the game shows is measured in the running game; see reports/haken.md."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import messages  # noqa: E402
import units  # noqa: E402
import sentences  # noqa: E402


class Sprite:
    def __init__(self, timer=None, moving=False):
        self.auto_die_delay_ms, self.moving_f = timer, moving


@pytest.mark.parametrize('sprite, passes', [
    (Sprite(1500), True), (Sprite(True), True), (Sprite(moving=True), True),
    (Sprite(), False), (Sprite(False), False),
    (Sprite(10), False),  # built only to measure a dialog's text, never seen
])
def test_news_is_what_the_game_takes_away_again(sprite, passes):
    assert messages._passes(sprite) == passes


class Unit:
    user_nickname = None

    def __init__(self, hers, identified):
        self.hers, self.identified = hers, identified

    def human_owned_p(self):
        return self.hers

    def ObserverI_identified_p(self):
        return self.identified

    def get_name_and_rank_for_user(self):
        return 'Lt. Wilson'

    def get_immediate_OrgI(self):
        return None

    def get_enemy_name_for_user(self):
        return 'GE Panther D'

    def get_USI(self):
        return self

    UncertainSpriteI = None


def test_an_enemy_is_named_only_once_the_player_has_identified_it():
    assert units.name(Unit(hers=True, identified=False)) == 'Lieutenant Wilson'
    assert units.name(Unit(hers=False, identified=True)) == 'German Panther D'
    assert units.name(Unit(hers=False, identified=False)) == sentences.TEXTS['uncertain_enemy']


def test_of_an_enemy_not_identified_yet_the_layer_says_what_the_grey_picture_shows():
    class UncertainVehicleCombatUnitSpriteMixIn:
        pass

    class GermanUncertainVehicleCombatUnitSprite(UncertainVehicleCombatUnitSpriteMixIn):
        pass

    cloud = Unit(hers=False, identified=False)
    cloud.UncertainSpriteI = GermanUncertainVehicleCombatUnitSprite()
    assert units.name(cloud) == 'uncertain enemy vehicle'


def test_a_working_name_that_is_only_an_id_gives_way_to_what_the_unit_is():
    class Tank(Unit):
        user_nickname, game_id = 'Sherman(75)', 'UStank_1'

        def get_name_and_rank_for_user(self):
            return self.user_nickname

        def LdrI_p(self):
            return False

    tank = Tank(hers=True, identified=True)
    assert units.name(tank) == 'Sherman 75'
    tank.user_nickname = 'Ustank 1'
    assert units.name(tank) == '1st Sherman 75'
    tank.user_nickname = 'Old Betsy 1'      # one that somebody meant
    assert units.name(tank) == 'Old Betsy 1'


def test_a_text_of_the_game_gets_the_name_the_layer_says_and_a_plain_word_is_left_alone(monkeypatch):
    class Squad:
        user_nickname = None

        def __init__(self, short):
            self.short = short

        def get_name_and_rank_for_user(self):
            return self.short

    monkeypatch.setattr(units, 'name', lambda unit: "Wilson's " + unit.short.partition('/')[0])
    hers = [Squad('1Squad/2Plt'), Squad('Jeep')]
    assert units.in_words('Only 1Squad/2Plt. The Jeep stays.', hers) == "Only Wilson's 1Squad. The Jeep stays."
