"""What a player downloads: all of the layer and nothing of the workbench, of the game or of this machine; and
that Loadstone is told the same of it."""
import ast
import hashlib
import json
import os
import re
import sys
import zipfile

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import pack  # noqa: E402



def test_the_workbench_and_what_is_of_this_machine_stay_behind():
    places = set(pack.contents())
    assert [place for place in places if not place.startswith('BurdenOfCommandAccess/')] == ['socks.py']
    names = {place.rpartition('/')[2] for place in places}
    assert not names & {'bridge.py', 'workbench.py', 'channel.py', 'start._pth', 'start.exe', 'boot.py', 'mount.py'}
    assert not any('__pycache__' in place for place in places)
    assert {'README.md', 'CREDITS.md', 'LICENSE', 'license_nvda_controllerclient.txt', 'nvdaControllerClient.dll',
            'version.txt', 'plugin.py'} <= names


def test_nothing_that_goes_along_needs_what_stays_behind():
    left = {name.removesuffix('.py') for name in pack.LEFT_OUT if name.endswith('.py')}
    for place, path in pack.contents().items():
        if not place.endswith('.py') or '/ocria/' in place:
            continue
        with open(path, encoding='utf-8') as file:
            tree = ast.parse(file.read())
        needs = {name.name for node in tree.body if isinstance(node, ast.Import) for name in node.names}
        assert not needs & left, place


@pytest.fixture
def made(tmp_path):
    mod, dist = tmp_path / 'mod', tmp_path / 'dist'
    (mod / 'start').mkdir(parents=True)
    (mod / 'ocria' / 'ocria-nano').mkdir(parents=True)
    dist.mkdir()
    (mod / 'ocria' / 'ocria-nano' / 'manifest.json').write_text('{}')
    (mod / 'start' / 'socks.py').write_bytes(b'the door')
    (mod / 'version.txt').write_text('1.2.3-beta.4\n')
    (dist / pack.INSTALLER).write_bytes(b'the installer')
    pack.pack(str(mod), str(dist))
    return dist


def test_without_the_recogniser_nothing_is_packed(tmp_path):
    with pytest.raises(AssertionError, match='fetch_ocria'):
        pack.pack(str(tmp_path), str(tmp_path / 'dist'))


def test_loadstone_gets_the_version_the_hash_and_all_the_mod_says_of_itself(made):
    release = json.loads((made / 'loadstone-release.json').read_text(encoding='utf-8'))
    package = made / release['artifacts'][0]['file']
    assert release['artifacts'][0]['sha256'] == hashlib.sha256(package.read_bytes()).hexdigest()
    assert release['version'] == '1.2.3-beta.4'
    with open(pack.MANIFEST, encoding='utf-8') as file:
        says = json.load(file)
    assert says.keys() - release.keys() == {'name', 'description', 'authors', 'license'}  # not said of a release
    with zipfile.ZipFile(package) as zipped:
        assert zipped.read('socks.py') == b'the door'
    assert release['installers'] == [{
        'file': pack.INSTALLER, 'sha256': hashlib.sha256(b'the installer').hexdigest(),
        'loadstoneVersion': '0.2.0', 'platform': 'windows'}]


def test_what_loadstone_looks_for_is_in_the_download():
    with open(pack.MANIFEST, encoding='utf-8') as file:
        says = json.load(file)
    looked_for = {check['fileExists'].removeprefix('${gameDir}/') for check in says['install'][1]['checks']}
    assert looked_for == {'socks.py', 'BurdenOfCommandAccess/plugin.py'} and looked_for <= set(pack.contents())


def test_the_version_is_one_loadstone_can_compare():
    with open(os.path.join(pack.MOD, 'version.txt'), encoding='utf-8') as file:
        assert re.fullmatch(r'\d+\.\d+\.\d+(-beta\.\d+)?', file.read().strip())
