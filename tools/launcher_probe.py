r"""Launcher probe: how far our own launcher gets, in four measurable steps.

    mod\start\start.exe tools\launcher_probe.py
    ... tools\launcher_probe.py --window     also steps 3 and 4: window and main menu

Without an argument the probe stops after step 2, so no window opens. With --window the game
really starts; it closes itself after the wait below and reports which screen it reached.
"""
import os
import sys
import threading
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import mount

WAIT_S = 25

# The game refuses to start windowed when the window is taller than the scaled desktop; it then
# blocks on a modal tkinter dialog. Anything within boc.ini's minimum (1200 x 768) and the scaled
# desktop is safe.
WINDOW_SIZE = (1200, 768)


def steps_1_and_2():
    finder, code = mount.mount()
    from hex_game.boc import BOC
    print('step 1: import chain complete, %d hex_game modules in the PYZ'
          % sum(1 for n in finder.toc if n.startswith('hex_game')))

    pl_main = mount.load_pl_main(code)
    print('step 1b: pl_main executed, main() callable:', callable(pl_main.main))

    BOC.setup()
    import hex_game.config.conf as conf
    HGI = conf.HG()
    print('step 2: BOC.setup() done, release %s, install check %s'
          % (HGI.get_value('exe_release_num'), pl_main.check_valid_install_p()))
    return pl_main, HGI


def watchdog():
    """After the wait, report which screen the game reached and let it close itself."""
    from hex_game.util.gt_debug_utils import get_GEI_early
    time.sleep(WAIT_S)
    GEI = get_GEI_early()
    if GEI is None:
        print('step 3/4: no GameEngine after %d seconds' % WAIT_S)
        os._exit(1)
    GDI = getattr(GEI, 'GameDisplayI', None)
    if GDI is None:
        print('step 3: GameEngine built but no GameDisplay after %d seconds - the game is stuck '
              'before the window opens' % WAIT_S)
        os._exit(1)
    print('step 3: pygame window', GDI)
    InterfaceI = GEI.get_InterfaceI()
    print('step 4: screen =', type(InterfaceI).__name__ if InterfaceI else 'none')
    GEI.quit()


def steps_3_and_4(pl_main, HGI):
    HGI.set_value('fullscreen_f', False)  # otherwise the game takes over the whole screen
    HGI.set_value('screen_win_size_x', WINDOW_SIZE[0])
    HGI.set_value('screen_win_size_y', WINDOW_SIZE[1])
    threading.Thread(target=watchdog, daemon=True).start()
    pl_main.main()


if __name__ == '__main__':
    pl_main, HGI = steps_1_and_2()
    if '--window' in sys.argv:
        steps_3_and_4(pl_main, HGI)
