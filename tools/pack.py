r"""Make what goes with a release on GitHub, in dist: py -3.12 tools\pack.py [--without-installer]

    burden-of-command-access.zip   what a player downloads, lying as it has to lie in the folder of the game:
                                   socks.py, which the game loads by itself, and the layer in a folder of its own,
                                   without the workbench
    loadstone-release.json         the same for Loadstone, the accessible mod manager that installs it for the
                                   player: what loadstone-packages says of the mod, with its version and the
                                   download's hash

The version stands in mod\version.txt. The recogniser has to be there, tools\fetch_ocria.py, and in dist the
installer that .github\workflows\installer.yml builds: every release carries it, because the front page links to it
in the newest one, and installers already out there take a newer one from it. --without-installer is for trying.
How Loadstone reads these is told in the SPEC.md of github.com/bradjrenshaw/loadstone, in its chapters 9 and 13.
"""
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MOD = os.path.join(ROOT, 'mod')
DIST = os.path.join(ROOT, 'dist')
MANIFEST = os.path.join(ROOT, 'loadstone-packages', 'burden-of-command-access.json')
FOLDER = 'BurdenOfCommandAccess'
LEFT_OUT = {'bridge.py', 'channel.py', 'workbench.py',   # the workbench
            'boot.py', 'launch.py', 'mount.py', 'start',   # the way in from the source
            'nvdaController.h'}                            # for who builds
RECOGNISER = 'ocria/ocria-nano/manifest.json'
INSTALLER = 'BurdenOfCommandAccessInstaller.exe'
WORKFLOW = os.path.join(ROOT, '.github', 'workflows', 'installer.yml')
DOOR = 'socks.py'  # beside BoC.exe
BESIDE = ('README.md', 'CREDITS.md', 'LICENSE')
FROZEN = ('manifestVersion', 'id', 'game', 'platforms', 'distributions', 'install', 'launch')


def contents(mod=MOD):
    """Per place in the folder of the game the file that goes there."""
    found = {name: os.path.join(ROOT, name) for name in BESIDE}
    for folder, inner, names in os.walk(mod):
        inner[:] = [name for name in inner if name != '__pycache__' and name not in LEFT_OUT]
        for name in names:
            path = os.path.join(folder, name)
            place = os.path.relpath(path, mod).replace(os.sep, '/')
            if name not in LEFT_OUT:
                found[place] = path
    return {DOOR: os.path.join(mod, 'start', DOOR),
            **{'%s/%s' % (FOLDER, place): path for place, path in sorted(found.items())}}


def installers(dist):
    """What tells an installer that is out there of this one: its hash, and the Loadstone it was built from."""
    with open(WORKFLOW, encoding='utf-8') as file:
        version = re.search(r'# Loadstone (\S+)', file.read()).group(1)
    with open(os.path.join(dist, INSTALLER), 'rb') as file:
        digest = hashlib.file_digest(file, 'sha256').hexdigest()
    return [{'file': INSTALLER, 'sha256': digest, 'loadstoneVersion': version, 'platform': 'windows'}]


def pack(mod=MOD, dist=DIST, installer=True):
    assert os.path.isfile(os.path.join(mod, *RECOGNISER.split('/'))), 'first run tools/fetch_ocria.py'
    os.makedirs(dist, exist_ok=True)
    with open(MANIFEST, encoding='utf-8') as file:
        says = json.load(file)
    with open(os.path.join(mod, 'version.txt'), encoding='utf-8') as file:
        version = file.read().strip()
    package = says['id'] + '.zip'
    with zipfile.ZipFile(os.path.join(dist, package), 'w', zipfile.ZIP_DEFLATED) as made:
        for place, path in contents(mod).items():
            made.write(path, place)
    with open(os.path.join(dist, package), 'rb') as file:
        digest = hashlib.file_digest(file, 'sha256').hexdigest()
    release = {**{name: says[name] for name in FROZEN}, 'version': version,
               'artifacts': [{'file': package, 'sha256': digest}],
               **({'installers': installers(dist)} if installer else {})}
    with open(os.path.join(dist, 'loadstone-release.json'), 'w', encoding='utf-8', newline='\n') as file:
        json.dump(release, file, indent=2)
    return version


if __name__ == '__main__':
    print('packed version', pack(installer='--without-installer' not in sys.argv), 'into', os.path.normpath(DIST))
