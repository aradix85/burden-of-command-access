"""What the bridge can be asked, and what it can be told to do.

Queries read and are always answered. Actions change the game and are refused when stale; see
channel.py. Everything here runs on the game's main loop, between two frames.

The log is the spine of the workbench: every event the game dispatches (bar the frame tick and
mouse motion) and every recorded call gets a sequence number. Each answer carries the number the
log stood at, the cursor; `events` with that cursor returns exactly what happened since. A session
therefore acts, then waits for the event it expects, instead of sleeping and hoping.

The meter records every string that becomes pixels - FontSprite.get_txt is where each of them
passes - so that `unspoken` can say what a sighted player could read and the layer never said. A
FontSprite subclass that overrides get_txt without super would be invisible to it. While the bridge
is on, the speech history is not a ring of fifty but everything, or that comparison would forget.
"""
import collections
import importlib
import itertools
import sys
import time

import speech

SAVE_NAME = 'access_probe_current'  # a save series of our own, so the player's is left alone
NOISE = ('TickEvent', 'MouseMotionEvent')


def was_said(text, history):
    """Whether the player heard this text: as a line of its own, or inside one, behind a name or a
    title. Fewer than three letters or digits say nothing about a line that happens to hold them."""
    return text in history or (sum(map(str.isalnum, text)) > 2
                               and any(text.strip() in line for line in history))


def skip_videos():
    """Make every dialog answer that it has no video, so it shows its still image at once.

    The game asks VideoSpriteI_available_p before it plays one, and answers no by itself for its
    own test bots; this takes that same road. Every class that defines the question is found in
    the live modules rather than listed here. Only for the workbench: a player wants the films.
    """
    patched = []
    for name, module in list(sys.modules.items()):
        if name.startswith('hex_game'):
            for cls in vars(module).values():
                if isinstance(cls, type) and 'VideoSpriteI_available_p' in vars(cls) \
                        and cls.__module__ == name:
                    cls.VideoSpriteI_available_p = lambda self: False
                    patched.append(cls.__name__)
    return patched


def silence_sound():
    """Mute the game at its sound engine, before the first note.

    A trial game runs behind what the owner is reading, and plays music from the menu on. The
    game's own volumes stay untouched, so it behaves as the player's does: FMOD's master channel
    group carries everything, the events on the buses and the sound a film plays from a file. It is
    muted where the game fetches the core system, which is before it loads a bank.
    """
    from ctypes import byref, c_void_p

    from hex_game.sound import FMOD_Sys
    inner = FMOD_Sys.set_fmod_core_system

    def set_fmod_core_system(self):
        inner(self)
        if self.fmod_loaded_f:  # the game's own guard: without FMOD there is no handle to pass
            group = c_void_p()
            self.fmod_lowlevel_dll.FMOD_System_GetMasterChannelGroup(self.fmod_core_system,
                                                                     byref(group))
            self.fmod_lowlevel_dll.FMOD_ChannelGroup_SetMute(group, 1)

    FMOD_Sys.set_fmod_core_system = set_fmod_core_system


def look_along():
    """The bridge in a game the owner herself plays from Steam: her films, her sound and the layer's voice stay."""
    import bridge
    bridge.install(*build(time.time(), videos=True, sound=True))


def build(started, videos=False, sound=False):
    """(queries, actions, stamp) for bridge.install. Call after the engine is mounted and before
    the game's main(): the sound is muted where the game starts its sound engine."""
    import hex_game
    import hex_game.config.conf as conf
    from hex_game.font_and_backdrop_sprite import FontSprite
    from hex_game.gameenginepart import GameEngineListener
    from hex_game.util.gt_debug_utils import get_GEI_early

    speech.history = collections.deque(speech.history)
    without_video = [] if videos else skip_videos()
    if not sound:
        silence_sound()
    visible = {}  # string -> class of the sprite that carried it
    counts = collections.Counter()
    log = collections.deque(maxlen=5000)  # (number, seconds since start, name, detail)
    numbers = itertools.count(1)
    cursor = [0]
    census = []

    def note(name, detail=None):
        cursor[0] = next(numbers)
        log.append((cursor[0], round(time.time() - started, 1), name, detail))

    inner_get_txt = FontSprite.get_txt

    def get_txt(self):
        txt = inner_get_txt(self)
        if isinstance(txt, str) and txt.strip():
            visible.setdefault(txt, type(self).__name__)
        return txt

    FontSprite.get_txt = get_txt

    class Census(GameEngineListener):
        listener_priority_n = -3

        def notify(self, EveI):
            name = type(EveI).__name__
            counts[name] += 1
            if name not in NOISE:
                note(name)

    def stamp():
        """Runs with every answer: start listening as soon as there is an engine to listen to."""
        if not census and get_GEI_early():
            census.append(Census(get_GEI_early().get_EveManagerI()))
        return {'cursor': cursor[0]}

    def alive(_):
        return {'release': conf.HG().get_value('exe_release_num'),
                'seconds_running': round(time.time() - started),
                'videos_skipped_in': without_video}

    def state(_):
        GEI = get_GEI_early()
        InterfaceI = GEI.get_InterfaceI() if GEI else None
        ModalI = InterfaceI.get_ModalI() if InterfaceI else None
        ModelI = InterfaceI.get_ModelI() if InterfaceI else None
        in_scenario = hasattr(ModelI, 'get_final_game_turn_n')  # the menu's model has no turns
        return {'screen': type(InterfaceI).__name__ if InterfaceI else None,
                'dialog': type(ModalI).__name__ if ModalI else None,
                'dialog_title': ModalI.get_title_txt() if ModalI else None,
                'turn': ModelI.get_curr_game_turn_n() if in_scenario else None,
                'last_turn': ModelI.get_final_game_turn_n() if in_scenario else None}

    def spoken(count):
        return list(speech.history)[-int(count or 10):]

    def unspoken(count):
        missed = sorted((s for s in visible if not was_said(speech.wording(s), speech.history)), key=len, reverse=True)
        return {'visible': len(visible), 'spoken_of_those': len(visible) - len(missed),
                'longest_unspoken': [[visible[s], s] for s in missed[:int(count or 20)]]}

    def events(argument):
        """'120' or '120,Commit': what the log holds after number 120, with that text in the name."""
        since, _, text = (argument or '0').partition(',')
        return [entry for entry in log if entry[0] > int(since) and text in entry[2]][:300]

    def counted(_):
        return dict(counts.most_common())

    def evaluate(expression):
        value = eval(expression, {'GEI': get_GEI_early(), 'hex_game': hex_game, 'speech': speech})
        return repr(value)[:4000]

    def record(argument):
        """'hex_game.mapview:MapView.process_UnitActionCommitEveI|a[1].get_PlanCI()': from now on
        every call of that method is a line in the log, named 'call ' plus the path, with the
        expression as its detail. The expression sees the arguments as a, the keywords as k and
        the result as r, after the call returned."""
        target, _, expression = argument.partition('|')
        module_name, _, path = target.partition(':')
        owner = importlib.import_module(module_name)
        *parents, attribute = path.split('.')
        for parent in parents:
            owner = getattr(owner, parent)
        inner = getattr(owner, attribute)

        def recorded(*a, **k):
            r = inner(*a, **k)
            detail = None
            if expression:
                try:
                    detail = repr(eval(expression, {'a': a, 'k': k, 'r': r, 'GEI': get_GEI_early(),
                                                    'hex_game': hex_game}))[:600]
                except Exception as trouble:
                    detail = 'expression failed: %s: %s' % (type(trouble).__name__, trouble)
            note('call ' + path, detail)
            return r

        setattr(owner, attribute, recorded)
        return 'recording ' + path

    def scenario(argument):
        """'cottonbalers' starts the scenario a fresh campaign points at; 'cottonbalers/02_red_beach.scen'
        starts that scenario on its own, as the menu's scenario list does. Either way by the
        game's own route: a save folder first, then the description the game loads from the file."""
        from hex_game.pl_save_game import gen_new_save_game_folder
        from hex_game.util.gt_scan_for_nu_content import ScanForNuScenContent
        GEI = get_GEI_early()
        HGI = conf.HG()
        HGI.set_value('save_folder_name', SAVE_NAME)
        HGI.set_value('save_filename', SAVE_NAME)
        gen_new_save_game_folder()
        folder, _, filename = (argument or 'cottonbalers').partition('/')
        if filename:
            GEI.build_CampaignI(None, None)
            description = ScanForNuScenContent.load_scen_descrip_txt_from_file(folder, filename)
        else:
            CampaignI = GEI.build_CampaignI(folder, folder + '.cam')
            folder, filename = CampaignI.get_scens_folder_name(), CampaignI.get_scen_filename()
            description = CampaignI.load_scen_descrip()
        GEI.change_InterfaceI(GEI.lkup_InterfaceCl_by_filename_ext(filename), description,
                              model_folder_name=folder, model_filename=filename)
        return '%s\\%s' % (folder, filename)

    def quit_game(_):
        get_GEI_early().quit()
        return 'quit asked'

    queries = {'alive': alive, 'state': state, 'spoken': spoken, 'unspoken': unspoken,
               'events': events, 'counted': counted}
    actions = {'eval': evaluate, 'record': record, 'scenario': scenario, 'quit': quit_game}
    return queries, actions, stamp
