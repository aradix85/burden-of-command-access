"""The player's settings survive a launcher that changes them and a game that dies."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import settings  # noqa: E402

HERS = '[player_settings]\nfullscreen_f = on\nsave_folder_name = \nvolume = 70%%\n\n[boc]\nother = 1\n\n'


def test_kept_values_go_back_and_the_rest_is_untouched(tmp_path):
    ini, kept = tmp_path / 'user.ini', str(tmp_path / 'kept.json')
    ini.write_text(HERS.replace('%%', '%'))
    settings.keep({'fullscreen_f': 'on', 'save_folder_name': ''}, kept)
    ini.write_text(ini.read_text().replace('fullscreen_f = on', 'fullscreen_f = off')
                   .replace('save_folder_name = ', 'save_folder_name = access_probe_current'))
    assert settings.put_back(str(ini), kept)
    assert ini.read_text() == HERS.replace('%%', '%')
    assert not os.path.exists(kept)


def test_nothing_kept_means_nothing_written(tmp_path):
    ini = tmp_path / 'user.ini'
    ini.write_text('[player_settings]\nfullscreen_f = off\n\n')
    assert not settings.put_back(str(ini), str(tmp_path / 'kept.json'))
    assert ini.read_text() == '[player_settings]\nfullscreen_f = off\n\n'


def test_what_was_never_kept_or_cut_off_halfway_gives_nothing_back_and_no_fault(tmp_path):
    kept = tmp_path / 'kept.json'
    settings.forget(str(kept))
    kept.write_text('{"fullscreen_f": "o')
    assert settings.left_behind(str(kept)) is None


def test_every_option_of_the_players_file_is_named(tmp_path):
    ini = tmp_path / 'user.ini'
    ini.write_text(HERS.replace('%%', '%'))
    assert settings.options(str(ini)) == ['fullscreen_f', 'save_folder_name', 'volume', 'other']


def test_an_option_an_update_took_away_does_not_stop_the_rest(tmp_path):
    ini, kept = tmp_path / 'user.ini', str(tmp_path / 'kept.json')
    ini.write_text('[player_settings]\nfullscreen_f = off\n\n')
    settings.keep({'gone_f': 'on', 'fullscreen_f': 'on'}, kept)
    assert settings.put_back(str(ini), kept)
    assert ini.read_text() == '[player_settings]\nfullscreen_f = on\n\n' and not os.path.exists(kept)
