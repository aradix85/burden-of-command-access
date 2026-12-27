"""What the game says of a unit, as lines: a short one for the lists, the card it shows of him, and the
combat screen before an attack. Used by ground.py, places.py and battlefield.py; messages.py takes the
name from here.

The card and the combat screen are rows of one kind on the screen: a label, a value and an explanation.
The game fills them for whoever looks, so of an enemy they hold no more than the player may know.
"""
import hexes
import sentences
from items import ask

TEXTS = sentences.TEXTS


def _in_full(unit, text):
    """A text with this unit's name in it, in full. The name a designer gave is often its id and no more, for
    himself: then what the game calls such a unit."""
    kind, given = getattr(type(unit), 'user_nickname', None), unit.user_nickname
    if kind and given != kind and given[-1:].isdigit() and given.lower() == unit.game_id.replace('_', ' ').lower():
        text = text.replace(given, sentences.numbered(given, kind))
    return sentences.in_full(text)


def name(unit):
    """A unit's name, in full: of her own with who leads it, as she asked for, a leader with his rank, and
    an enemy's once he is identified. Before that the game draws grey men, a gun or a vehicle with a question
    mark, and his name would give away more."""
    if not unit.human_owned_p():
        return _in_full(unit, unit.get_enemy_name_for_user()) if unit.ObserverI_identified_p() \
            else _cloud(unit)
    full, leader = _in_full(unit, unit.get_name_and_rank_for_user()), leader_of(unit)
    if not leader or unit.LdrI_p():
        return full
    return sentences.led_by(full, _in_full(leader, leader.get_name_and_rank_for_user()), leader.player_character_p())


def _cloud(unit):
    kinds = {kind.__name__ for kind in type(unit.get_USI().UncertainSpriteI).__mro__}
    return next((words for kind, words in TEXTS['clouds'].items() if kind in kinds), TEXTS['uncertain_enemy'])


def _moving(unit):
    """The wheel beside a vehicle that has not halted since it moved: it cannot fire, and is harder to hit."""
    sign = getattr(unit.get_USI(), 'MovingIconSpriteI', None)
    return TEXTS['moving'] if sign and sign.show_p() else None


def leader_of(unit):
    """Who leads it now, on the map before anywhere else, or None. The game looks for one down the whole
    company, so for a captain it finds the first of his lieutenants: he leads that himself."""
    org = unit.get_immediate_OrgI()
    found = org and (unit.find_immediate_OrgI_LdrI(True) or unit.find_immediate_OrgI_LdrI(False))
    return unit if found and unit.LdrI_p() and found.get_immediate_OrgI() is not org else found


def platoon(member):
    """'Lieutenant Wilson's platoon', 'your company': the men a leader has under him."""
    leader, org = leader_of(member), member.get_immediate_OrgI()
    if not org:
        return TEXTS['no_platoon']
    if not leader:
        return org.get_immediate_org_name_for_user()
    kind = TEXTS['groups'][min(org.get_rank_n(), 1)]
    return TEXTS['led_by_her'] % kind if leader.player_character_p() else TEXTS['led_by'] % (name(leader), kind)


def in_words(text, hers):
    """A text of the game in which it shortens a name of these units, with the name as the layer says it."""
    for unit in hers:
        short = unit.get_name_and_rank_for_user()
        if short in text and _in_full(unit, short) != short:
            text = text.replace(short, name(unit))
    return text


def facing(unit):
    """Which way it stands, or None for an enemy that is only a cloud on the screen."""
    if unit.human_owned_p() or unit.ObserverI_identified_p():
        return TEXTS['faces'] % hexes.SIDES[unit.get_facing()]
    return None


def brief(unit):
    """A unit in a list or on a hex. Of her own what it can still do and how it bears up; of an enemy she
    has identified what the game shows by a colour: its word for his morale is a rougher one then."""
    if not unit.human_owned_p():
        return sentences.enemy(name(unit), unit.spent_p(), unit.lkup_psy_name_by_morale_n(unit.morale), _moving(unit)) \
            if unit.ObserverI_identified_p() else name(unit)
    left = TEXTS['spent'] if unit.spent_p() else sentences.counted('orders', unit.orders_n)
    sprite = unit.get_USI()
    shown = [TEXTS['hiding']] if sprite.get_BSI().get_UnitHidingSpriteI().show_HidingSpriteI_p() else []
    shown += [words for state, words in TEXTS['states'].items() if getattr(unit, state)()]
    shown += filter(None, [_moving(unit)])
    return sentences.unit(name(unit), selected=sprite.selected_p(), left=left, shown=shown,
                          idle=not unit.spent_p() and not unit.activatable_p(),
                          morale=unit.lkup_psy_name_by_morale_n(unit.morale), suppression=unit.suppress)


def _rows():
    """The rows of the card or the combat screen that is up now, column by column."""
    from hex_game import combat_display_and_hud
    from hex_game.util.gt_debug_utils import get_GEI_early
    display = get_GEI_early().get_InterfaceI().get_GDI()
    rows = {id(sprite): sprite for pad in (display, *display.get_ViewIs()) for sprite in pad.get_active_SpriteIs()
            if sprite.draw_f and isinstance(sprite, combat_display_and_hud.AttrCombatDisplaySprite)}

    def place(sprite):
        rect = sprite.calc_SurfaceI_group_draw_rect()
        return rect.x, rect.y
    return sorted(rows.values(), key=place)


def _chance(holder):
    """What the meter on it shows, or None when it has none, or one the game leaves empty: it then holds a
    number of -999."""
    meter = getattr(holder, 'ProbabilitySpriteI', None)
    number = meter.get_probability_n() if meter and meter.draw_f else None
    return None if number is None or number < 0 else sentences.chance(number)


def _row(sprite):
    value = _chance(sprite) or sprite.gen_val_txt()
    help_text = ask(sprite, 'gen_mouse_over_txt')
    if help_text and help_text.startswith('<'):  # '<placeholder content>'
        help_text = None
    label = sprite.gen_label_txt()
    return sentences.row('' if label == 'None' else label, value, help_text)  # a row that only says why not


def card(unit):
    """Everything the game shows of this unit when its portrait is pointed at."""
    sprite = unit.get_USI()
    sprite.show_UnitInfoDisplayI()
    rows = _rows()[1:]  # without the first, the name again
    rule = unit.get_permit_fire_condition() if unit.human_owned_p() else None
    minds = unit.get_active_unit_mindset_tags() if unit.LdrI_p() and unit.human_owned_p() else []
    lines = [*filter(None, (brief(unit), facing(unit), rule and TEXTS['fires'] % rule.replace('_', ' '))),
             *(sentences.titled(TEXTS['mindset'] % tag.replace('_', ' '),
                                ' '.join(unit.gen_unit_mindset_mouse_over_status_str(tag).split())) for tag in minds),
             *map(_row, rows)]
    sprite.hide_UnitInfoDisplayI()
    return lines


def _carried_out(pointer):
    """'Morale Check! about 60 percent': the chance that the men do it at all, from the meter the game draws
    at the target or at the mouse. None where it draws none."""
    chance = _chance(pointer)
    if not chance:
        return None
    meter = pointer.ProbabilitySpriteI  # from the flank the game puts another word in the place of 'Morale Check!'
    word = next((word for name in ('MCMessageSpriteI', 'TargetCursorMsgI') if (word := getattr(meter, name, None))), None)
    return ' '.join(filter(None, (word and word.get_txt(), chance)))


def _does(fight, men, other):
    """What these do to that one in this fight, in the figures the combat screen has for it: of a tank the
    chance that it is knocked out, of men the suppression. Nothing when they do not fire at him."""
    from hex_game.combat_display_and_hud import DamageHeaderCombatDisplaySprite
    shots = [shot for shot in fight.get_raw_AttackIs() if shot.UnitI in men and shot.TargetI is other]
    if not shots:
        return None
    if any(shot.hard_AttackI_by_WpnI_p() for shot in shots):
        if other.fow_uncertain_p():  # the game leaves its figures out: they would give away that he has armour
            return None
        return TEXTS['knocked_out'] % sentences.chance(fight.estimate_overall_to_damage_perc(other))
    figures = [DamageHeaderCombatDisplaySprite.gen_val_txt(_Row(fight, man, other)) for man in men]
    return TEXTS['suppresses'] % sum(map(int, figures))


class _Row:
    """As much of a row of the combat screen as the game's own sum for it asks for."""

    def __init__(self, fight, unit, other):
        self.fight, self.unit, self.other = fight, unit, other

    def eligible_p(self):
        return True, None, None

    def get_UnitI(self):
        return self.unit

    def get_ColI(self):
        return self

    def get_sample_opposing_UnitI(self):
        return self.other

    def get_PlanCI(self):
        return self.fight


def exchange(men, foe):
    """What the game expects when these fire at him: what they do to him and what he does back. It reckons
    without drawing the combat screen, which takes half a second. None when they cannot fire at him."""
    plan = foe.get_USI().get_MVI().gen_UnitsPlanCI('ShootCCl', foe.get_HexI().get_HSI(), estimate_f=True,
                                                   USIs=[man.get_USI() for man in men])
    if not plan.poss_p(just_built_f=True)[0]:
        return None
    plan.calc_estimated_DamageEveIs(defer_restore_f=True)  # the figures count only until it is restored
    try:
        fight = plan.get_combat_PlanCI()
        theirs = list(dict.fromkeys(shot.UnitI for shot in fight.get_raw_AttackIs() if shot.UnitI not in men))
        back = [(name(man), words) for man in men if (words := _does(fight, theirs, man))]
        return sentences.exchange(_does(fight, men, foe), back, len(men) > 1)
    finally:
        plan.restore_firefight_conditions()


def leads(game_map):
    """The portrait of the leader these units act under, with the game's word on it, 'Will Lead', 'Leading!',
    'In Command', and its explanation. None when it shows none."""
    display = game_map.get_LeadershipDisplayI()
    portrait = display and display.get_PointLdrSmallPortraitSpriteI()
    if not portrait or not portrait.draw_f:
        return None
    return '%s: %s' % (name(portrait.get_LdrI()), portrait.calc_status_txt()[0]), \
        ask(portrait.StatusSpriteI, 'gen_mouse_over_txt')


def expect(kind, unit, foe):
    """The combat screen for this unit, which has to be selected, against him; kind is 'shoot' or 'assault'."""
    him = foe.get_USI()
    game_map = him.get_MVI()
    him.gen_InteractionHUDI(him.lkup_action_state(kind)[1], [unit.get_USI()])
    lines = attack(game_map)
    game_map.cleanup_HUDI()
    return lines


def attack(game_map):
    """What the mouse brings up where it points: whether the men do it at all, and over an enemy the combat
    screen, for each side who it is, then its chances and what counts for and against it. Hers comes first."""
    screen = game_map.get_HUDI()
    first = _carried_out(screen.TargetCursorI if screen else game_map.get_MCI())
    rows = _rows() if screen else []
    lines = [first] if first else []
    for hers in (True, False):
        side = [sprite for sprite in rows if bool(sprite.actor_p()) is hers]
        if side:
            lines += [name(side[0].get_UnitI()), *map(_row, side)]
    return lines
