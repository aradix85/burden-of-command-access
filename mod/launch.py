r"""The game with the layer from the source, for who works on it. A player starts it from Steam; see plugin.py.

    mod\start\start.exe                           the game, speaking
    mod\start\start.exe mod\launch.py --bridge    and the workbench bridge; see tools\bridge.py
    ... mod\launch.py --bridge --videos           the workbench skips the films; this keeps them
    ... mod\launch.py --bridge --speak            the workbench is silent, layer and game; this
                                                  gives both their sound

A workbench run is not the player playing: the game writes in her settings which hints she has seen and which
scenarios she has unlocked, so afterwards every option gets its old value back.
"""
import os
import sys
import time

import game
import layer
import mount
import settings


def main():
    started = time.time()
    workbench_on = '--bridge' in sys.argv
    if workbench_on:
        # The workbench's window opens behind whatever the owner is reading. A hint of the game's
        # own SDL, found by name in its SDL2.dll; a caller can still set it to 0.
        os.environ.setdefault('SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN', '1')
    hers = os.path.join(game.GAME, 'user.ini')
    settings.put_back(hers)  # a run that died left hers with us
    _, code = mount.mount()
    from hex_game.boc import BOC
    pl_main = mount.load_pl_main(code)
    BOC.setup()
    layer.enter(settings.options(hers) if workbench_on else layer.OURS)
    if workbench_on:
        import bridge
        import speech
        import workbench
        speak = '--speak' in sys.argv  # one switch: the layer's voice and the game's sound
        speech.muted = not speak
        bridge.install(*workbench.build(started, videos='--videos' in sys.argv, sound=speak))
    try:
        pl_main.main()
    finally:
        layer.leave()
    BOC.teardown()


if __name__ == '__main__':
    main()
