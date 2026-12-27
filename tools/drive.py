r"""Hands for a measuring session: open a scenario, step past its dialogs, select, act, read back.

    py -3.12 tools\drive.py start cottonbalers/demo_bardenberg.scen     until the player may act
    py -3.12 tools\drive.py walk                                        past the dialogs open now
    py -3.12 tools\drive.py units                                       own units and revealed enemies

A script imports this for the rest: ask, press, start, walk, select, arm, act, shoot, end_round,
units, enemies, record, cursor, since. Everything goes through the bridge and the game's own entries, without the
mouse; reports\slagveld.md says what each entry is. Research only: this is not how the layer acts.
Runs under any Python; tools\bridge.py starts and stops the game.
"""
import ast
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge
import channel

MODEL = 'GEI.get_InterfaceI().get_ModelI()'
VIEW = MODEL + '.get_MapViewI()'
HUMAN = MODEL + '.get_human_PlayerI()'
DIALOG = 'GEI.get_InterfaceI().get_ModalI()'
BUTTONS = DIALOG + '.get_ViewI().get_DialogChoicesColI().get_WidgetIs()'
BUSY_S = 40  # a busy machine answers late


def ask(expression):
    """The value of a Python expression in the game process. No answer or an error ends the script."""
    answer = bridge.ask(channel.ACTION, 'eval', expression, wait_s=BUSY_S)
    if answer is None or not answer['ok']:
        sys.exit('the game did not answer %s: %s' % (expression[:80], answer and answer['error']))
    try:
        return ast.literal_eval(answer['result'])
    except (ValueError, SyntaxError):
        return answer['result']


def query(name, argument=None):
    answer = bridge.ask(channel.QUERY, name, argument, wait_s=BUSY_S)
    if answer is None:
        sys.exit('the game did not answer %s' % name)
    return answer


def state():
    return query('state')['result']


def cursor():
    """The number the game's log stands at: read it before acting, then ask since(cursor)."""
    return query('alive')['cursor']


def since(number, text=''):
    """The log after that number, entries whose name holds the text: [number, seconds, name, value]."""
    return query('events', '%d,%s' % (number, text))['result']


def record(target, expression=''):
    """From now on every call of 'module:Class.method' is a log entry named 'call Class.method'."""
    return bridge.ask(channel.ACTION, 'record', target + ('|' + expression if expression else ''), wait_s=BUSY_S)


def start(scenario, past_dialogs=True):
    """Start the game if none runs, open 'campaign/file.scen' from the main menu, and wait for it."""
    if not bridge.running():
        bridge.launch()
    for _ in range(3):  # refused as stale is a known no on a busy machine: ask again
        answer = bridge.ask(channel.ACTION, 'scenario', scenario, wait_s=BUSY_S)
        if answer is None or answer['ok']:
            break
    if answer is None or not answer['ok']:
        sys.exit('the scenario was not accepted: %r' % (answer,))
    if not bridge.wait_for('InterfaceStartedEvent', answer['cursor'], 120):
        sys.exit('the scenario did not start')
    return walk() if past_dialogs else state()


def press(*names):
    """Press and release each key, by pygame's name, in the game's own input: it arrives as a key of
    the player's does, although the window is behind. The game drops keys without the focus, so the
    first call makes it believe it has that, in this trial game only."""
    for name in names:
        ask("exec(\"import pygame\\nhex_game.controller.gt_app_focused_p = lambda: True\\n"
            "for kind in (pygame.KEYDOWN, pygame.KEYUP):\\n"
            "    pygame.event.post(pygame.event.Event(kind, key=pygame.key.key_code(%r), mod=0, unicode=%r))\") or 1"
            % (name, name if len(name) == 1 else ''))
        time.sleep(0.5)  # the game takes two keys in quick succession in a story for one slip


def walk(quiet_s=8, give_up_s=300):
    """Answer every dialog with its first choice until none has been open for quiet_s seconds.
    Turn 0 of a scenario does not count as quiet: nothing can be ordered before turn 1."""
    quiet, began = 0, time.time()
    while quiet < quiet_s:
        if time.time() - began > give_up_s:
            sys.exit('still a dialog or turn 0 after %d seconds: %s' % (give_up_s, state()))
        now = state()
        if not now['dialog'] and now['turn'] != 0:
            quiet += 1
            time.sleep(1)
            continue
        quiet = 0
        if not now['dialog']:
            time.sleep(1)
            continue
        if now['dialog'] != 'StoryChoiceBox' and ask("hasattr(%s, 'gen_and_prep_ChoicesColI')" % DIALOG):
            ask(BUTTONS + "[0].do_action() or 'first button'")
        else:
            ask(DIALOG + " and %s.gen_and_post(__import__('hex_game.event').event."
                "SimKeystrokeEvent, __import__('pygame').K_1) and 'posted'" % DIALOG)
        time.sleep(0.9)
    return state()


def units():
    """Own units on the map: (class, hex, orders, spent, facing)."""
    return ask("[(type(u).__name__, (u.get_HexI().map_x, u.get_HexI().map_y), u.orders_n, bool(u.spent_p()), "
               "u.get_facing()) for u in %s.UnitIs if u.get_HexI()]" % HUMAN)


def enemies():
    """The enemies the game shows the player: (class, hex, identified)."""
    return ask("(lambda P: [(type(u).__name__, (u.get_HexI().map_x, u.get_HexI().map_y), bool(u.identified_p(P))) "
               "for u in P.calc_revealed_EnemyIs(incl_spent_f=True)])(%s)" % HUMAN)


def select(spot):
    """Select every unit on that hex; returns the classes now selected."""
    return ask("(lambda MV: [MV.deselect_all_selected(), [s.turn_on_selected() for s in MV.get_HSI(%d, %d)."
               "get_USIs().sprites()], [type(s.get_UnitI()).__name__ for s in MV.get_selected_USIs()]][2])(%s)"
               % (*spot, VIEW))


def arm(order):
    """Click that order's button on each selected unit that has it: (class, disabled, state after)."""
    return ask("(lambda MV: [(type(U.get_UnitI()).__name__, (lambda b: b and [bool(b.disabled_p()), b.click(), "
               "U.get_special_action_state()][::2])(U.find_special_action_ButtonI_by_state(%r))) "
               "for U in MV.get_selected_USIs()])(%s)" % (order, VIEW))


def act(spot):
    """What a right click on that hex does for the selection: move, or the armed order."""
    return ask("exec(\"MV = %s\\nT = MV.get_HSI(%d, %d)\\nMV._calc_processing_HSI = lambda ev: T\\ntry:\\n"
               "    MV.process_do_action_by_HSI(None)\\nfinally:\\n    del MV._calc_processing_HSI\\n\") or 'acted'"
               % (VIEW, *spot))


def shoot(spot):
    """What a right click on the first unit on that hex does for the selection: ordinary fire."""
    return ask("%s.get_HSI(%d, %d).get_USIs().sprites()[0].process_do_action_by_USI(None) or 'acted'"
               % (VIEW, *spot))


def end_round():
    return ask("%s.curr_PlayerI_end_player_round() or 'asked'" % MODEL)


def main(words):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if words[:1] == ['start'] and len(words) == 2:
        print(start(words[1]))
    elif words == ['walk']:
        print(walk())
    elif words == ['units']:
        print('own: %s\nenemies: %s' % (units(), enemies()))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
