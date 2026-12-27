"""The bridge inside the game: a session asks the running game, the game answers.

A workbench, off unless launch.py is started with --bridge, or its files lie beside the layer in the folder of the
game, where no download puts them; see plugin.py. The protocol is channel.py; what can be
asked is workbench.py.

Two halves, because the game thread never waits on disk. A thread of our own reads requests and
writes answers and touches nothing of the game - it must not even import a game module, since an
import from a second thread can hang for good while the main thread is importing. The main loop
carries the requests out: EventManager.consume_event_queue runs once per frame on the thread that
dispatches every event, so a handler sees the game between two frames, never halfway through one.
"""
import queue
import threading
import time
import traceback

import channel


def install(queries, actions, stamp):
    """Call on the main thread, after the engine is mounted and before the main loop starts.
    stamp() returns what every answer carries besides its result: the workbench's cursor."""
    from hex_game.eventmanager import EventManager
    inbox, outbox = queue.Queue(), queue.Queue()

    def disk():
        # The game installs a hook that swallows an exception from our threads, so a reader that
        # died would look exactly like a game that does not answer.
        try:
            while True:
                for request in channel.take_requests(channel.FOLDER):
                    inbox.put(request)
                while not outbox.empty():
                    channel.write_answer(channel.FOLDER, outbox.get())
                time.sleep(0.1)
        except Exception:
            traceback.print_exc()

    consume = EventManager.consume_event_queue

    def consume_event_queue(self):
        while not inbox.empty():
            reply = channel.answer(inbox.get(), queries, actions, time.time())
            outbox.put({**reply, **stamp()})
        return consume(self)

    EventManager.consume_event_queue = consume_event_queue
    threading.Thread(target=disk, name='bridge', daemon=True).start()
