"""What the selected units can do now, as one list in whole sentences: be the unit, as in a room of a MUD.
First where it stands and who is near, then whom it can fire at, where it can go, what lies further on, and
its orders. Enter does a line, arrow right tells more about it. Used by battlefield.py.

A player need not read the map for it. Hexes that lie together and are the same to her, the same ground, the
same cover, as safe as each other, are one place. The order of the lines is no advice: enemies by distance,
places by their cover.
"""
import ground
import hexes
import places
import sentences
import units

TEXTS = sentences.TEXTS
COVER = ('very_high', 'high', 'medium', 'low', 'no_cover')


class Choice:
    """A line: its words, what Enter does, and what arrow right tells, a function that gives lines."""

    def __init__(self, words, do, more=None):
        self.words, self.do, self.more = words, do, more


def _kind(hex_here):
    """What makes one hex the same to her as another."""
    ground_there = hex_here.get_HexI()
    return (COVER.index(ground_there.lkup_intrinsic_cover_name()), hex_here.marker_showing_p('enemy_targetable'),
            ', '.join(ground.signs(hex_here)), ground.terrain(ground_there))


def _far_from_here(there):
    return hexes.distance(ground.anchor().get_map_xy(), there.get_map_xy())


def areas(reachable):
    """The hexes she can reach as places: a list of hexes each, the nearest first. What the story points at and
    the objectives come first, then the best cover."""
    from_here = ground.anchor()
    left = sorted((there for there in reachable if there is not from_here), key=_far_from_here)
    found = []
    while left:
        area = [left.pop(0)]
        kind = _kind(area[0])
        for member in area:  # it grows while it is walked
            beside = [there for there in left if hexes.distance(member.get_map_xy(), there.get_map_xy()) == 1
                      and _kind(there) == kind]
            area += beside
            left = [there for there in left if there not in beside]
        found.append((kind, area))
    return [area for _kind_of_it, area in sorted(found, key=lambda one: (not one[0][2], *one[0][:2]))]


def _place(area, on_the_way):
    cover, fired_at, signs, terrain = _kind(area[0])
    return sentences.place(signs, terrain, ground.cover(area[0]) or TEXTS['no_cover'], ground.where(area[0]),
                           fired_at, len(area), on_the_way)


def _enemy_at(hex_here):
    return ', '.join(units.brief(unit) for unit in ground.standing(hex_here) if not unit.human_owned_p())


def go(battle):
    """A line per place in reach. One of several hexes opens as those hexes, each with its nearest enemy."""
    exposed = places.ways(battle.chosen())

    def choice(area):
        if len(area) == 1:
            return Choice(TEXTS['go_to'] % _place(area, area[0].get_HexI() in exposed), lambda: battle.act_on(area[0]),
                          lambda: ground.everything(area[0]))

        def hexes_of_it():
            foes = places.enemies()

            def words(there):
                near = places.nearest(there, foes)
                return ', '.join(filter(None, (ground.where(there), there.get_HexI() in exposed and TEXTS['on_the_way'], near and TEXTS['from_there'] % (
                    units.name(near), hexes.where(there.get_map_xy(), near.get_map_xy())))))
            return battle.offer([Choice(words(there), lambda there=there: battle.act_on(there),
                                        lambda there=there: ground.everything(there))
                                 for there in sorted(area, key=_far_from_here)])
        return Choice(TEXTS['go_to'] % _place(area, all(there.get_HexI() in exposed for there in area)), hexes_of_it, lambda: ground.everything(area[0]))
    return [choice(area) for area in areas(there for there in ground.every() if there.showing_reachable_p())]


def _far():
    """What lies out of reach and is worth going to: objectives, what the story points at, enemies."""
    found = [place for kind in ('objectives', 'arrows', 'enemies') for place in places.KINDS[kind]()
             if not place.hex.showing_reachable_p() and not place.hex.showing_shootable_p()
             and place.hex is not ground.anchor()]
    return list({place.hex: place for place in reversed(found)}.values())[::-1]


def now(battle):
    """The whole list."""
    chosen = battle.chosen()
    here = ground.anchor()
    near = places.nearest(here, places.enemies())
    danger = places.fire_at(chosen)
    stand = ', '.join(filter(None, (
        '. '.join(map(units.brief, chosen)), ground.terrain(here.get_HexI()), ground.cover(here),
        *(danger or [near and TEXTS['enemy_at'] % (units.name(near), ground.where(near.get_HexI().get_HSI()))]))))
    choices = [Choice(stand, None, lambda: [line for unit in chosen for line in units.card(unit)])]
    leads = units.leads(ground.view())
    if leads:
        choices.append(Choice(leads[0], None, lambda: [leads[1]] if leads[1] else []))
    for place in places.KINDS['targets']():
        if place.hex.showing_shootable_p():
            foe = next(unit for unit in ground.standing(place.hex) if not unit.human_owned_p())
            choices.append(Choice(TEXTS['fire_at'] % ', '.join(filter(None, (
                _enemy_at(place.hex), ground.where(place.hex), units.exchange(chosen, foe)))),
                                  battle.engaging(foe), lambda there=place.hex: battle.expect(there)))
    choices += go(battle)
    far = _far()
    if far:
        choices.append(Choice(sentences.counted('further', len(far)), lambda: battle.offer(
            [Choice(place.line(), lambda place=place: battle.towards(place.hex),
                    lambda place=place: ground.everything(place.hex)) for place in far])))
    beside = [unit for unit in ground.standing(here) if unit.human_owned_p() and unit is not chosen[0]]
    if beside:  # a click on the portrait of the one takes the others along, or leaves them
        choices.append(Choice(TEXTS['take_along' if len(chosen) == 1 else 'leave_behind'] % ', '.join(
            map(units.name, beside)), battle.toggling(chosen[0])))
    orders = battle.buttons()
    choices += [Choice(sentences.order(item.brief(), units.name(item.control.get_UnitI()), '', None),
                       battle.arming(item), lambda item=item: [item.line()])
                for item in orders if not item.control.disabled_p()]
    if any(item.control.disabled_p() for item in orders):
        choices.append(Choice(TEXTS['other_orders'], battle.all_orders))
    return choices


def overview(battle):
    """The whole battle, as one look at the map gives it: in one line how it stands, then the enemies that
    matter now, her platoons, the objectives and how it stands with winning."""
    field = places.Field()
    now_there, others = field.matter()
    lines = [Choice(field.glance(), None)]
    lines += [_foe(battle, field, foe) for foe in now_there]
    if others:
        lines.append(Choice(sentences.counted('other_foes', len(others)),
                            lambda: battle.offer([_foe(battle, field, foe) for foe in others])))
    lines += [Choice(group.line(), lambda group=group: battle.offer(_platoon(battle, group))) for group in places.groups()]
    if places.held()[0]:
        lines.append(Choice(TEXTS['objectives_held'] % places.held(), lambda: battle.offer([
            Choice(place.line(), lambda place=place: battle.walk_to(place.hex),
                   lambda place=place: ground.everything(place.hex)) for place in places.KINDS['objectives']()])))
    lines += [Choice(line, None) for line in places.winning()]
    end = ground.view().TurnStatusDisplayButtonI
    warning = end.primary_game_turn_might_be_done_if_pass_p() and end.gen_mouse_over_title_txt()
    return [*lines, Choice(', '.join(filter(None, (TEXTS['end_round'], warning))), lambda: battle.do('end round', None),
                           lambda: [line for line in end.gen_mouse_over_txt().splitlines() if line.strip('- ')])]


def _foe(battle, field, foe):
    return Choice(field.about(foe), lambda: battle.take_on(foe), lambda: units.card(foe))


def _platoon(battle, group):
    return [Choice(place.line(), battle.selecting(place.unit) if place.unit.human_owned_p()
                   else lambda place=place: battle.take_on(place.unit), lambda place=place: units.card(place.unit))
            for place in group.places()]


def against(battle, foe):
    """Her units together against one enemy. A round is played with one platoon, so the one that can do most
    against him stands here unit by unit, the others as a line each; at whom of hers he can fire comes last.
    After what she chose she is back here, so that the next unit can follow up."""
    field = places.Field()
    lines = [Choice(field.about(foe), None, lambda: units.card(foe))]
    for number, men in enumerate(field.platoons(foe)):
        if number == 0:
            lines += _with(battle, field, men, foe)
        else:
            able = len(field.of_them(men, foe))
            lines.append(Choice(', '.join((units.platoon(men[0]), sentences.counted('of_them', able) if able
                                           else TEXTS['none_of_them'])),
                                lambda men=men: battle.offer(_with(battle, field, men, foe))))
    hit = field.fired_at_by(foe)
    if hit:
        lines.append(Choice(sentences.counted('fires_at', len(hit)), lambda: battle.offer([Choice(', '.join(
            filter(None, (units.brief(unit), ground.cover(unit.get_HexI().get_HSI())))), battle.selecting(unit),
            lambda unit=unit: units.card(unit)) for unit in hit])))
    return lines


def _with(battle, field, men, foe):
    """What these can do to him: fire, with what the game expects of it, assault him, or go where they can
    fire at him from. The nearest first."""
    fire, assault, move = [], [], []
    for unit in sorted(men, key=lambda unit: hexes.distance(unit.get_map_xy(), foe.get_map_xy())):
        fires = unit in field.can_fire_at(foe)
        found, assaults = places.reach_of(unit, foe, look=not fires)
        if fires:
            fire.append(Choice(TEXTS['fires_with'] % ', '.join(filter(None, (
                units.brief(unit), units.exchange([unit], foe)))), battle.engaging(foe, unit),
                battle.sizing_up('shoot', unit, foe)))
        elif found:
            move.append(Choice(', '.join((TEXTS['move'] % units.brief(unit), sentences.counted('positions', len(found)))),
                               lambda unit=unit, found=found: battle.offer(_positions(battle, unit, found)),
                               lambda unit=unit: units.card(unit)))
        order = assaults and unit.get_USI().find_special_action_ButtonI_by_state('assault')  # a leader has none
        if order and not order.disabled_p():
            assault.append(Choice(TEXTS['assaults_with'] % units.brief(unit), battle.engaging(foe, unit, 'assault'),
                                  battle.sizing_up('assault', unit, foe)))
    return fire + assault + move or [Choice(TEXTS['nothing_to_him'], None)]


def _positions(battle, unit, found):
    """The hexes this unit can go to, best cover first, and of those the ones where no enemy can fire."""
    def order(one):
        return COVER.index(one[0].lkup_intrinsic_cover_name()), *one[1:]
    lines = []
    for ground_there, danger, on_the_way in sorted(found, key=order):
        there = ground_there.get_HSI()
        lines.append(Choice(TEXTS['go_to'] % sentences.place(
            ', '.join(ground.signs(there)), ground.terrain(ground_there),
            ground.cover(there) or TEXTS['no_cover'], ground.where(there, unit), danger, 1, on_the_way),
            battle.sending(unit, there), lambda there=there: ground.everything(there)))
    return lines


def aim(battle):
    """For the order that is active: whom it can be given to, or where to, or for one that turns a unit which
    way. What the order itself marks on the map says which of these it is; one without marks of its own is a
    way of moving."""
    if battle.order == 'change_facing':
        around = zip(hexes.SIDES, ground.anchor().get_HexI().surround_HexIs, strict=True)
        return [Choice(side, lambda there=there: battle.act_on(there.get_HSI())) for side, there in around if there]
    marks = battle.active()[0].HSM_labels or ['reachable']
    if not {'shootable', 'assaultable', 'bene'}.intersection(marks):
        return go(battle)
    found = [Choice(place.line(), lambda place=place: battle.act_on(place.hex),
                    lambda place=place: battle.expect(place.hex)) for place in places.KINDS['targets']()]
    if any(there.showing_shootable_p() for there in ground.every() if not ground.standing(there)):
        found.append(Choice(TEXTS['other_hex'], battle.point_out))
    return found
