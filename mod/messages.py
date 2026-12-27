"""Speak what the game writes on the map and over it, outside a dialog. reports\\haken.md, `The hook
per text carrier`, says where each text lives and why these are the methods.

Everything the game puts up and takes away again by itself is news, and it is all built in one
constructor: a bark, the outcome of a roll, a refusal, a morale check, a change in a unit's state, a
unit revealed, whose round it is. What it leaves up is a label, a button or a row of a display, and
stays silent here. The game builds a message at the moment it shows it, so a message it holds back,
because the same one is still up, is never spoken.

The combat conditions of a shot come and go in the same way, as a column of words over the target.

Four things stay up and are news all the same, and each has a hook of its own: the lasting message
of the tutorial, an arrow, the lines of a splash screen, and the hint on a loading screen.

Everything that happens on the map goes through news.py, which bundles it: a fight gives twenty lines in a
second. What the enemy does and what a walk of her own comes to, the game only draws; the layer says it,
as far as it can be seen.

A few warnings, such as a save that cannot be read, open a Windows box that stops the game until it
is answered. NVDA reads it only once it has the focus, so its text is spoken here.
"""
import ground
import news as bundled
import places
import sentences
import speech
import units
from hook import after, before

SEEN_MS = 100  # the game builds a dialog's texts once with a timer of 10 ms, only to measure them


def _passes(sprite):
    """Whether the game takes this away again by itself: after a time, or at the end of its way.
    A timer of True is the game's default time."""
    timer = sprite.auto_die_delay_ms
    return sprite.moving_f or timer is True or (timer or 0) >= SEEN_MS


def install():
    from hex_game import bannersprite, concept_plan, eventmanager, gamedisplay, hexsprite, mapview, messagesprite
    from hex_game import messagesprite_unit_attrs, special_effects, story_ink, tkinter_gui, video_sprite
    from hex_game import hex as hex_module
    # What was spoken last: several sprites can show one event, and a shot that is not answered
    # shows its conditions again when it lands.
    told = {'event': None, 'shot': None}

    def in_words(text):
        """Between two scenarios and in the menu there are no units to name, or no model that knows them; and the
        hint on the loading screen comes before there is anything."""
        hers = getattr(ground.model(), 'get_human_PlayerI', lambda: None)()
        return units.in_words(text, hers.UnitIs) if hers else text

    speech.wording = in_words

    def seen(unit):
        """Where a unit is from the one of hers it is nearest to."""
        there = unit.get_HexI() and unit.get_HexI().get_HSI()
        near = there and places.nearest(there, places.own())
        return places.beside(there, near) if near else ''

    def news(message, _result, *args, **kwargs):
        # A film speaks for itself, and the game hides the hint on it once it was shown three times.
        if not _passes(message) or isinstance(message, video_sprite.VideoMessageSprite):
            return
        name = units.name(message.get_UnitI()) if hasattr(message, 'get_UnitI') else None
        text = message.get_txt() or ''
        if not text.strip() and hasattr(message, 'get_verbose_txt'):
            text = message.get_verbose_txt() or ''  # a picture: the word the tutorials write with it
        if isinstance(message, messagesprite_unit_attrs.UnitAttrChangeSprite):
            event = message.ModelObjI
            if told['event'] is event:
                return
            told['event'] = event
            change = sentences.unit_change(None, type(message).__name__, event.calc_net_change_val(),
                                           text, sentences.TEXTS)
            return bundled.add('change', name, change, message.get_UnitI())
        if isinstance(message, messagesprite_unit_attrs.RevealedStatusMessageSprite) \
                and not message.get_UnitI().human_owned_p():
            return bundled.add('seen', name, seen(message.get_UnitI()))
        if not text.strip() and not message.title_txt:
            print('[NO WORDS]', type(message).__name__)  # a picture nobody has told her of
        line = sentences.message(name, in_words(message.title_txt or ''), in_words(text))
        if line and name is None and isinstance(message.get_RefI(), hexsprite.HexSprite):
            place = ground.where(message.get_RefI())
            if message.get_RefI() is not ground.anchor():  # over the selected units it is about them
                line = sentences.titled(line, place)
        if line:
            bundled.add('line', None, line)

    def conditions(column, _result, *args, **kwargs):
        words = ', '.join(condition.get_txt() for condition in column.get_WidgetIs())
        shot = column.PlanCI, column.get_sample_TargetI()
        if words and _passes(column) and shot != told['shot']:  # the combat screen's column stays
            told['shot'] = shot
            fires, plan = column.get_sample_AttackerI(), shot[0]
            action = 'assault' if plan.assault_p() and fires in plan.get_UnitIs() else 'shoot'
            bundled.add('shot', units.name(fires) if visible(fires) else None, words, (fires, shot[1]),
                        (action, units.name(shot[1])))

    def visible(unit):
        return unit.human_owned_p() or not unit.hidden_p()

    def acted(game_map, _result, event):
        """Every action that is carried out, hers and the enemy's. The game draws them all, also what
        cannot be seen: only who is in sight is named, and nobody in sight is nothing said."""
        plan = event.get_PlanCI()
        shown = [unit for unit in plan.get_UnitIs() if visible(unit)]
        action = plan.get_action_state()
        words = sentences.TEXTS['actions'].get(action, action.replace('_', ' '))
        if not words or not plan.op2:  # a retreat with nowhere to go
            return
        there, who = plan.op2.get_HSI(), ', '.join(map(units.name, shown))
        near = places.nearest(there, places.own())
        place = places.beside(there, near) if near else ''
        if action == 'barrage':  # where it lands everybody sees; the guns mostly stand off the map
            by = ', '.join(units.name(unit) for unit in shown if unit.get_HexI())
            bundled.add('barrage', by, place, plan, sentences.TEXTS['smoke_lands'] if plan.smoke_p() else words)
        elif not shown:
            return
        elif action in ('move', 'retreat'):
            if shown[0].get_HexI() is not plan.op2:
                return  # it did not come through, for want of room
            bundled.add('walk', who, None if shown[0].human_owned_p() else place, shown[0],
                        (action, plan.op1.get_map_xy(), plan.op2.get_map_xy()))
        elif '%s' in words:
            at = ground.standing(there)
            if at:
                bundled.add('fire', who, None, (shown[0], at[0]), (action, ', '.join(map(units.name, at))))
            else:  # recon by fire
                bundled.add('line', who, sentences.TEXTS['fires_there'] % place)
        else:
            bundled.add('line', who, words)

    def turned(order, _result):
        """The order to turn is only drawn. A unit that turns while it walks or fires is no news."""
        unit = order.get_UnitI()
        if units.facing(unit):
            bundled.add('turn', units.name(unit), units.facing(unit), unit)

    def waypoint(game_map, _result, _sprites, hex_here):
        """The game draws a mark on the hex, or takes it away again. A hex out of reach gets none."""
        there = hex_here in game_map.get_waypoint_HSIs()
        speech.say(sentences.TEXTS['waypoint'] if there else sentences.TEXTS['no_waypoint'])

    def lasting(command, _result):
        for part in command.get_initial_arg_vals():  # the title, then the text
            if part:
                bundled.add('once', None, part, part)  # the story often sets it three times over

    def arrow_on_hex(hex_here, sprite, txt=None, *args, **kwargs):
        if sprite is None:  # the same arrow was already there
            return
        if txt:
            bundled.add('line', None, sentences.titled(sprite.txt, ground.where(hex_here.get_HSI())))
        else:
            bundled.add('once', None, sentences.TEXTS['bare_arrows'], 'arrows')  # a minefield is twenty at once

    def arrow_on_button(command, _result):
        # Once per command: the game hangs the same arrow on that button of every unit.
        tag, txt = command.get_initial_arg_vals()
        bundled.add('line', None, sentences.pointed(command.cleanup_args(tag, txt)[1], tag.replace('_', ' ')))

    def chained(chain, _result, SpriteI):
        text = SpriteI.get_txt() if hasattr(SpriteI, 'get_txt') else None
        if isinstance(text, str) and text.strip():
            speech.say(text)

    def box(window, title, message=None, *args, query=None, **kwargs):
        bundled.flush()
        speech.say(sentences.titled(title, message or query))

    after(messagesprite.MessageSprite, '__init__', news)
    after(bannersprite.CombatConditionsCol, '__init__', conditions)
    after(mapview.MapView, 'set_waypoint', waypoint)
    after(mapview.MapView, 'process_UnitActionCommitEveI', acted)
    after(eventmanager.EventManager, 'consume_event_queue', lambda manager, _result: bundled.tick())
    after(concept_plan._UnitChangeFacingEveEleC, 'ModelI_commit_the_req', turned)
    after(story_ink.MessageBoxCommand, 'gen_MessageBoxI', lasting)
    after(hex_module.Hex, 'add_ArrowSpriteI', arrow_on_hex)
    after(story_ink.NonHexArrowCommand, 'execute', arrow_on_button)
    after(special_effects.SpriteChainMixIn, 'inject_SpriteChainAddInI', chained)
    after(gamedisplay.GameDisplay, 'draw_MsgI_early_to_GDI', lambda display, _, txt: (bundled.flush(), speech.say(txt)))
    for window in ('GT_MessageBox', 'GT_OKBox', 'GT_YesNoBox', 'GT_AbortRetryIgnore'):
        before(getattr(tkinter_gui, window), '__init__', box)
