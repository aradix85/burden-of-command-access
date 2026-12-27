"""The places of the battlefield as lists, one per kind: her units, the enemies in sight, what the
selected units can do something to, the objectives, what the story points at, cover in reach. Used by
battlefield.py.

Her own units stand per platoon, the leader first, so that a list she knows does not change its order
when she walks; everything else is nearest first. A list is asked anew at every key, so it holds what is
there now; the place she was at is found back, also when it has moved.
"""
import ground
import hexes
import items
import sentences
import units

TEXTS = sentences.TEXTS
MOST = 5  # enemies the whole battle names at once; the others are behind one line


class Place:
    """A line of a list: which hex, what is said of it, and which unit it is about, if any. Where it is
    counts from the selected units, or from the one of hers it lies nearest to, when that is given: for
    that one itself nothing is said."""

    def __init__(self, hex_here, words, unit=None, near=None):
        self.hex, self.words, self.unit, self.near = hex_here, words, unit, near
        self.key = unit or hex_here

    def line(self):
        where = ground.where(self.hex) if not self.near \
            else ground.numbers(self.hex) if self.near is self.unit else beside(self.hex, self.near)
        return ', '.join(filter(None, (self.words, where)))


def own():
    """Her units on the map, per platoon, a leader before his men."""
    there = [unit for unit in ground.player().UnitIs if unit.get_HexI() and unit.full_cautious_alive_p()]
    platoons = list(dict.fromkeys(unit.get_immediate_OrgI() for unit in there))
    return sorted(there, key=lambda unit: (platoons.index(unit.get_immediate_OrgI()), not unit.LdrI_p()))


def enemies():
    """In sight and still in the fight: for a moment the game lists one who has just fallen."""
    return [unit for unit in ground.player().calc_revealed_EnemyIs() if unit.get_HexI() and unit.full_cautious_alive_p()]


def _far(hex_here, unit):
    return hexes.distance(hex_here.get_map_xy(), unit.get_map_xy())


def nearest(hex_here, among):
    """The unit that stands nearest to a hex, None when there are none."""
    return min(among, key=lambda unit: _far(hex_here, unit), default=None)


def beside(hex_here, unit):
    """"2 hexes south of Wilson's 1st Squad": how two stand to each other, whoever is selected."""
    if unit.get_map_xy() == hex_here.get_map_xy():
        way = TEXTS['on_top'] % units.name(unit)
    else:
        way = TEXTS['of'] % (hexes.where(unit.get_map_xy(), hex_here.get_map_xy()), units.name(unit))
    return ', '.join(filter(None, (way, ground.numbers(hex_here))))


def _by_hers(places):
    """Each with the unit of hers it lies nearest to, what lies nearest first."""
    hers = own()
    for place in places:
        place.near = nearest(place.hex, hers)
    return sorted(places, key=lambda place: _far(place.hex, place.near) if place.near else 0)


def _of(unit):
    hex_here = unit.get_HexI().get_HSI()
    return Place(hex_here, ', '.join(filter(None, (units.brief(unit), ground.cover(hex_here)))), unit)


def _nearest_first(places):
    from_here = ground.anchor()
    if not from_here:
        return places
    return sorted(places, key=lambda place: hexes.distance(from_here.get_map_xy(), place.hex.get_map_xy()))


def _targets():
    """Whom the game marks for the selected units, or for the order that is active: enemies to fire at or
    to assault, her own men to help. Artillery marks the whole country round, her own men included: there
    the cursor is the way to a hex without an enemy."""
    found = []
    for hex_here in ground.every():
        there = ground.standing(hex_here)
        enemy = any(not unit.human_owned_p() for unit in there)
        marks = [TEXTS['marks'][mark] for mark, wanted in
                 (('shootable', enemy), ('assaultable', enemy), ('bene', there)) if wanted and hex_here.marker_showing_p(mark)]
        if marks:
            found.append(Place(hex_here, ', '.join([*map(units.brief, there), *marks])))
    return found


def _signed(hex_here):
    return Place(hex_here, ', '.join(ground.signs(hex_here)))


def _objectives():
    return [_signed(goal.get_HexI().get_HSI()) for goal in ground.model().get_MapObjectiveIs()]


def _arrows():
    return [_signed(hex_here) for hex_here in ground.every() if hex_here.get_ArrowSpriteI()]


def _covered():
    return [Place(hex_here, '%s, %s' % (ground.cover(hex_here), ground.terrain(hex_here.get_HexI())))
            for hex_here in ground.every() if hex_here.showing_reachable_p() and ground.cover(hex_here)]


def held():
    """How many objectives there are, and how many of them are hers."""
    owners = [goal.get_OwnerI() for goal in ground.model().get_MapObjectiveIs()]
    return len(owners), sum(bool(owner and owner.human_p()) for owner in owners)


KINDS = {'units': lambda: [*map(_of, own())],
         'enemies': lambda: _by_hers([*map(_of, enemies())]),
         'targets': lambda: _nearest_first(_targets()),
         'objectives': lambda: _by_hers(_objectives()),
         'arrows': lambda: _nearest_first(_arrows()),
         'cover': lambda: _nearest_first(_covered())}


class Group:
    """A platoon of hers and what it stands against: every enemy counts with the platoon of the unit he is
    nearest to, so that each is named once and nobody is left out."""

    def __init__(self, name, men, foes):
        self.name, self.men, self.foes = name, men, foes

    def line(self):
        ready = [unit for unit in self.men if not unit.spent_p() and unit.activatable_p()]
        hit = [unit for unit in self.men if unit.find_threatening_revealed_enemy_HexIs()]
        near = min((_far(foe.get_HexI(), unit) for foe in enemies() for unit in self.men), default=None)
        return sentences.group(self.name, len(self.men), len(ready), len(self.foes), near, len(hit))

    def places(self):
        """Its units, each with the enemy nearest to it, and then those enemies."""
        lines = []
        for unit in self.men:
            place = _of(unit)
            place.near = unit  # one distance a line: how far its enemy is
            foe = nearest(place.hex, [foe.unit for foe in self.foes])
            place.words = ', '.join(filter(None, (
                place.words, foe and '%s %s' % (units.name(foe), hexes.where(unit.get_map_xy(), foe.get_map_xy())),
                unit.find_threatening_revealed_enemy_HexIs() and TEXTS['marks']['enemy_targetable'])))
            lines.append(place)
        return lines + self.foes


def groups():
    platoons, foes = {}, KINDS['enemies']()
    for unit in own():
        platoons.setdefault(unit.get_immediate_OrgI(), []).append(unit)
    return [Group(units.platoon(men[0]), men, [foe for foe in foes if foe.near in men])
            for men in platoons.values()]


def _can_fire(unit, foe, from_there=None):
    """Whether this unit can fire at him, or could from that hex: the game's answer for one shot, which gives
    the same as its list of all of them, ten times as fast."""
    return unit.shoot_poss_any_TargetI_p([foe], from_there or unit.get_HexI(), foe.get_HexI())


def winning():
    """How it stands with winning, in the game's words."""
    from hex_game import men_vs_mission_vcs_buttons
    return [items.Item([sprite]).line() for sprite in ground.view().get_GDI().get_active_SpriteIs()
            if isinstance(sprite, men_vs_mission_vcs_buttons.VCsRootButton)]


class Field:
    """Both sides at once: which of her units that can still act this round can fire at which enemy, and
    which enemy can fire at which of hers. All by the game's own answer."""

    def __init__(self):
        self.able = [unit for unit in own() if not unit.spent_p() and unit.activatable_p()]
        hers = own()
        self.foes = sorted(enemies(), key=lambda foe: _far(foe, nearest(foe, hers)) if hers else 0)
        self.shooters = {}  # per enemy, once it has been asked: that is the slow question
        self.in_reach = [foe for foe in self.foes if any(
            _can_fire(unit, foe) for unit in sorted(self.able, key=lambda unit, foe=foe: _far(foe, unit)))]
        self.danger = {unit: unit.find_threatening_revealed_enemy_HexIs() or [] for unit in hers}

    def can_fire_at(self, foe):
        if foe not in self.shooters:
            self.shooters[foe] = [unit for unit in self.able if _can_fire(unit, foe)]
        return self.shooters[foe]

    def fired_at_by(self, foe):
        return [unit for unit, there in self.danger.items() if foe.get_HexI() in there]

    def glance(self):
        model = ground.model()
        leader = model.get_active_LdrI()
        return sentences.glance(
            model.get_curr_game_turn_n(), model.get_final_game_turn_n(), leader and units.name(leader), len(self.able),
            len(self.foes), len(self.in_reach), sum(map(bool, self.danger.values())))

    def matter(self):
        """The enemies that matter now, the nearest few that she can fire at or that can fire at her, and then
        the others."""
        now = [foe for foe in self.foes if foe in self.in_reach or self.fired_at_by(foe)][:MOST]
        return now, [foe for foe in self.foes if foe not in now]

    def platoons(self, foe):
        """Who can still act, per platoon: the one that can do most against him first."""
        found = {}
        for unit in self.able:
            found.setdefault(unit.get_immediate_OrgI(), []).append(unit)
        return sorted(found.values(), key=lambda men: (-len(self.of_them(men, foe)), _far(foe, nearest(foe, men))))

    def of_them(self, men, foe):
        return [unit for unit in men if unit in self.can_fire_at(foe)]

    def about(self, foe):
        """An enemy as she has to do with him."""
        there = foe.get_HexI().get_HSI()
        near = nearest(there, own())
        return ', '.join(filter(None, (
            units.brief(foe), ground.cover(there), near and beside(there, near),
            *(sentences.counted(what, len(who)) for what, who in
              (('can_fire', self.can_fire_at(foe)), ('fires_at', self.fired_at_by(foe))) if who))))


def _reach(men, start=None):
    """What these can reach, by the game's own answer: per hex whether an enemy can fire at it, and whether one
    can on the way there; and the hexes with an enemy they can assault. To a hex where none can fire the game
    goes round what is under fire when it can, and everywhere else the shortest way."""
    reach = ground.view().get_MapI().calc_reachable_HexIs
    there, ways, assaults, _routes, danger, *_rest = reach(men, start)
    exposed = {one for one in there if any(step in danger for step in ways[one]['best_score_path'][1:-1])}
    if exposed:
        round_it = reach(men, start, avoid_enemy_targetable_f=True)[1]
        exposed = {one for one in exposed if one in danger or one not in round_it}
    return {one: (one in danger, one in exposed) for one in there}, assaults


def ways(men):
    """The hexes these can reach where an enemy can fire at them on the way, from the last waypoint if there is one."""
    waypoints = ground.view().get_waypoint_HSIs()
    start = waypoints[-1].get_HexI() if waypoints else None
    return {one for one, (_there, on_the_way) in _reach(men, start)[0].items() if on_the_way}


def reach_of(unit, foe, look=True):
    """Where this unit can go now to fire at him from there, a hex, whether an enemy can fire at it and whether
    one can on the way, unless there is no need to look for that; and whether it can assault him."""
    there, assaults = _reach([unit])
    return [(one, *danger) for one, danger in there.items() if look and one is not unit.get_HexI()
            and _can_fire(unit, foe, one)], foe.get_HexI() in assaults


def _who_is(hex_here):
    """The revealed enemies on a hex and where that is, None when there are none."""
    there = [units.name(unit) for unit in ground.standing(hex_here) if not unit.human_owned_p()]
    return ', '.join((*there, ground.where(hex_here))) if there else None


def fire_at(men):
    """Who can fire at these units, as words."""
    who = dict.fromkeys(_who_is(there.get_HSI()) for unit in men
                        for there in unit.find_threatening_revealed_enemy_HexIs() or [])
    return [TEXTS['fires_at_it'] % one for one in who]


def fire(men):
    """Who can fire at these units of hers, and at whom they can fire: only what is revealed, by the
    game's own answer. The marks on the map will not do: they are those of the order that is active. Pairs
    of a line and the place it is about."""
    lines = {}
    for unit in men:
        for ground_there in unit.find_threatening_revealed_enemy_HexIs() or []:
            there = ground_there.get_HSI()
            lines[TEXTS['fires_at_it'] % _who_is(there)] = Place(there, None)
    for ground_there in ground.view().get_MapI().calc_shootable_HexIs_for_grp(men):
        there = ground_there.get_HSI()
        if _who_is(there):
            lines[TEXTS['it_fires_at'] % _who_is(there)] = Place(there, None)
    return [*lines.items()]


class Places:
    """Where she is in the lists."""

    def __init__(self):
        self.kind, self.at = 'units', None  # at is the key of the line she is on

    def step(self, by):
        """The next line of this kind, the first when she was on none, None past an end."""
        lines = KINDS[self.kind]()
        now = next((i for i, place in enumerate(lines) if place.key is self.at), None)
        there = now + by if now is not None else 0
        if not 0 <= there < len(lines):
            return None
        self.at = lines[there].key
        return lines[there]

    def change(self, by):
        """The first line of the next kind that holds anything, with the name of the kind and how many
        there are before it; None when there is no such kind."""
        names = list(KINDS)
        for step in range(1, len(names) + 1):
            kind = names[(names.index(self.kind) + by * step) % len(names)]
            lines = KINDS[kind]()
            if lines:
                self.kind, self.at = kind, lines[0].key
                return '%s, %d' % (TEXTS['kinds'][kind], len(lines)), lines[0]
        return None
