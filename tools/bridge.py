r"""Start the game with the bridge, ask it questions, tell it what to do, and stop it.

    py -3.12 tools\bridge.py launch                 start the game, wait until it answers
    py -3.12 tools\bridge.py launch --videos        the same, with the films the workbench skips
    py -3.12 tools\bridge.py launch --speak         the same, with the layer's speech and the game's
                                                    sound: the workbench has neither
    py -3.12 tools\bridge.py quit                   stop the game, wait until it is gone

    py -3.12 tools\bridge.py alive
    py -3.12 tools\bridge.py state
    py -3.12 tools\bridge.py spoken 20
    py -3.12 tools\bridge.py unspoken 30
    py -3.12 tools\bridge.py events 120,Commit      the log after number 120, names holding Commit
    py -3.12 tools\bridge.py counted
    py -3.12 tools\bridge.py wait NuGameTurnEvent 120 30    until the log holds it after 120, or 30 s

    py -3.12 tools\bridge.py do scenario cottonbalers/02_red_beach.scen
    py -3.12 tools\bridge.py do record "hex_game.unitsprite:UnitSprite.bark|a[1]"
    py -3.12 tools\bridge.py do eval "GEI.get_InterfaceI()"

A word after `do` is an action, anything else a query; one argument may follow. Every answer
carries a cursor, the number the game's log stood at: act, then wait from the cursor of the call
that acted, and the event is found even if it came before the wait began. Runs under any Python.
Exit status 2 means no answer came, which says unknown, not no: do not repeat an
action, ask `state` instead.
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(BASE, 'mod'))
import channel
import game
import settings

WAIT_S = 8
LAUNCH_LOG = os.path.join(os.path.dirname(channel.FOLDER), 'launch.txt')
PID_FILE = os.path.join(os.path.dirname(channel.FOLDER), 'game.pid')
SAVES = os.path.join(game.GAME, 'saved games')


def ask(kind, name, argument=None, wait_s=WAIT_S):
    """Send one request and return the answer, or None when none came within wait_s seconds."""
    request_id = '%d-%d' % (time.time() * 1000, os.getpid())
    channel.write_request(channel.FOLDER, request_id, kind, name, argument, time.time())
    deadline = time.time() + wait_s
    while time.time() < deadline:
        answer = channel.take_answer(channel.FOLDER, request_id)
        if answer is not None:
            return answer
        time.sleep(0.1)
    return None


def wait_for(name, since=0, timeout_s=30):
    """The first log entry after `since` whose name holds `name`, or None after timeout_s."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        answer = ask(channel.QUERY, 'events', '%d,%s' % (since, name), wait_s=3)
        if answer and answer['ok'] and answer['result']:
            return answer['result'][0]
        time.sleep(0.2)
    return None


def running():
    """The process id of the game this bridge started, while that process still exists."""
    if not os.path.isfile(PID_FILE):
        return None
    with open(PID_FILE) as f:
        pid = f.read().strip()
    listed = subprocess.run(['tasklist', '/FI', 'PID eq %s' % pid, '/NH'], capture_output=True, text=True)
    return pid if pid in listed.stdout.split() else None


def launch(flags=(), timeout_s=90):
    """Start the game with the bridge in its own process and return its first `alive` answer.
    One game at a time: a second start is refused while the first process exists, answering or not."""
    if running() or ask(channel.QUERY, 'alive', wait_s=2):
        sys.exit('a game with the bridge is already running: quit it first')
    os.makedirs(os.path.dirname(LAUNCH_LOG), exist_ok=True)
    command = [game.STARTER, os.path.join(BASE, 'mod', 'launch.py'),
               '--bridge', *flags]
    with open(LAUNCH_LOG, 'w', encoding='utf-8') as log:
        process = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, cwd=BASE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
    with open(PID_FILE, 'w') as f:
        f.write(str(process.pid))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        answer = ask(channel.QUERY, 'alive', wait_s=3)
        if answer:
            return answer
    stop()
    sys.exit('the game did not answer within %d seconds and was stopped; its output is in %s'
             % (timeout_s, LAUNCH_LOG))


def stop():
    """End the game's process tree for certain, and put the player's settings back: a game that
    is killed cannot do that itself."""
    pid = running()
    if pid:
        subprocess.run(['taskkill', '/PID', pid, '/T', '/F'], capture_output=True)
    settings.put_back(os.path.join(game.GAME, 'user.ini'))


def quit_game(timeout_s=90):
    """Ask the game to stop and wait until its process is gone. Returns 'gone', or 'killed' when
    it did not go by itself and had to be stopped, or 'not ours to stop': a game the owner started from Steam is
    hers to close. The game stops answering at once but takes half a minute to close in a large scenario: not
    answering is not gone."""
    if not os.path.isfile(PID_FILE):
        return 'not ours to stop'
    ask(channel.ACTION, 'quit')
    deadline = time.time() + timeout_s
    while time.time() < deadline and running():
        time.sleep(1)
    how = 'killed' if running() else 'gone'
    stop()  # also for a game that was already gone: killed from outside, it left her values with us
    os.remove(PID_FILE)
    return how


def saves():
    """The save folders in the game folder. A trial that starts a game from the menu leaves one of its
    own there, which the player would find under Continue: it has to go again, with her permission."""
    return sorted(name for name in os.listdir(SAVES) if os.path.isdir(os.path.join(SAVES, name)))


def main(words):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if not words:
        sys.exit(__doc__)
    if words[0] == 'launch':
        print(json.dumps(launch(words[1:])['result'], indent=1))
        return 0
    if words[0] == 'quit':
        how = quit_game()
        print('the game is %s; saves in the game folder: %s' % (how, ', '.join(saves()) or 'none'))
        return 1 if how == 'killed' else 0
    if words[0] == 'wait':
        found = wait_for(words[1], int(words[2]) if len(words) > 2 else 0,
                         int(words[3]) if len(words) > 3 else 30)
        print(json.dumps(found, ensure_ascii=False) if found else 'not seen: %s' % words[1])
        return 0 if found else 2
    kind = channel.QUERY
    if words[0] == 'do':
        kind, words = channel.ACTION, words[1:]
    name, argument = words[0], words[1] if len(words) > 1 else None
    answer = ask(kind, name, argument)
    if answer is None:
        print('no answer to %s within %d seconds: unknown' % (name, WAIT_S))
        return 2
    print(json.dumps(answer.get('result', answer.get('error')), indent=1, ensure_ascii=False))
    print('cursor %s' % answer.get('cursor'), file=sys.stderr)
    return 0 if answer['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
