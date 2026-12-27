"""What the game says of a hex: a line for every step of the cursor, and all of it on request. Used by
battlefield.py and places.py.

The game marks the hexes for the units that are selected: in reach, to be fired at, under enemy fire.
Those marks are asked, not worked out. Only what is revealed is named: what stands hidden on a hex the
game shows nobody.
"""
import hexes
import sentences
import units

TEXTS = sentences.TEXTS
FAR = 99  # movement points enough for any route: with the real ones the game finds none


def model():
    """None while the game is still loading: then there is no interface yet, or not even an engine."""
    from hex_game.util.gt_debug_utils import get_GEI_early
    engine = get_GEI_early()
    interface = engine and engine.get_InterfaceI()
    return interface and interface.get_ModelI()


def view():
    """The game's map view, or None when no battlefield is open."""
    return model().get_MapViewI() if hasattr(model(), 'get_MapViewI') else None


def player():
    return model().get_human_PlayerI()


def every():
    """Every hex of the map, as the sprites the game marks."""
    game_map = view()
    column = 0
    while game_map.get_HSI(column, 0):
        row = 0
        while hex_here := game_map.get_HSI(column, row):
            yield hex_here
            row += 1
        column += 1


def standing(hex_here):
    """The units the player knows to stand there: her own first, then the revealed ones, a leader after
    the men he stands with."""
    there = sorted((sprite.get_UnitI() for sprite in hex_here.get_alive_USIs()), key=lambda unit: bool(unit.LdrI_p()))
    return [unit for unit in there if unit.human_owned_p()] \
        + [unit for unit in there if not unit.human_owned_p() and unit.ObserverI_revealed_p()]


def anchor():
    """The hex everything is measured from: that of the selected units, or else of her own character."""
    selected = view().get_selected_USIs_HSI()
    if selected:
        return selected
    hers = [unit for unit in player().UnitIs if unit.get_HexI()]
    first = next((unit for unit in hers if unit.player_character_p()), hers[0] if hers else None)
    return first and first.get_USI().get_HSI()


def numbers(hex_here):
    """'column 5, row 3', when the player has that setting of the game on. The game itself then writes them only
    for its developer."""
    return TEXTS['column_and_row'] % tuple(hex_here.get_map_xy()) if wanted('show_map_xy_f') else None


def wanted(option):
    """A setting of the game's."""
    from hex_game.config import conf
    return conf.HG().get_value(option)


def where(hex_here, from_here=None):
    """How far and which way it is from the selected units, or from that one."""
    start = from_here or anchor()
    way = hexes.where(start.get_map_xy(), hex_here.get_map_xy()) if start else None
    return ', '.join(filter(None, (way, numbers(hex_here)))) or None


def marks(hex_here):
    """What the game shows about it for the selected units. That they reach their own hex is no news."""
    own = view().get_selected_USIs_HSI() is hex_here
    there = [words for mark, words in TEXTS['marks'].items()
             if hex_here.marker_showing_p(mark) and not (own and mark == 'reachable')]
    return there + ([TEXTS['waypoint']] if hex_here in view().get_waypoint_HSIs() else [])


def cover(hex_here):
    """The game's word for the cover there, None when there is none."""
    word = hex_here.get_HexI().lkup_intrinsic_cover_name()
    return None if word == 'no_cover' else TEXTS['cover'] % word.replace('_', ' ')


def terrain(ground):
    """The game's own words for what lies on it, and ours for what it only draws: ruins, a wrecked gun, who fell
    there or gave himself up. The nearest class that has words says which."""
    drawn = [next((TEXTS['remains'][kind.__name__] for kind in type(overlay).__mro__ if kind.__name__ in TEXTS['remains']), None)
             for overlay in ground.get_TerrainOverlayIs() if not overlay.terrain_key]
    return ', '.join(filter(None, (sentences.terrain(ground.get_terrain_keys()), *dict.fromkeys(drawn))))


def signs(hex_here):
    """What the arrow of the story says there, and when it is an objective whose that is and what it is
    worth. An objective has no name of its own but that arrow."""
    arrow, goal = hex_here.get_ArrowSpriteI(), hex_here.get_MapObjectiveI()
    text = arrow and (arrow.txt or TEXTS['arrow'])
    support = [TEXTS['support_comes']] if hex_here.get_HexI().targeted_by_friendly_support_p() else []
    if not goal:
        return support + ([text] if text else [])
    owner = goal.get_OwnerI()
    whose = 'none' if not owner else 'ours' if owner.human_p() else 'theirs'
    return [*support, text or TEXTS['objective'], TEXTS['owners'][whose],
            TEXTS['worth'] % goal.lkup_vps(player().side)]


def stops(men, hex_here):
    """For a hex that is too far for one move: the hexes on the game's own route to it where these units
    can stop now, the farthest first, each with its number on that route; and how long the route is. It
    starts at the last waypoint, and where an enemy stands it leads to the hex beside him."""
    if any(not unit.human_owned_p() for unit in standing(hex_here)):
        beside = [there for there in hex_here.get_surround_HSIs() if not standing(there)]
        hex_here = min(beside, key=lambda there: hexes.distance(men[0].get_map_xy(), there.get_map_xy()),
                       default=hex_here)
    start = [there.get_HexI() for there in view().get_waypoint_HSIs()] or [men[0].get_HexI()]
    route = view().get_MapI().calc_bestpath(men, start[-1], hex_here.get_HexI(), start_APs=FAR,
                                            legal_p_fn=men[0].gen_bestpath_legal_p_fn())
    there = [(number, step[0].get_HSI()) for number, step in enumerate(route, 1)]
    return [(number, stop) for number, stop in reversed(there) if stop.showing_reachable_p()], len(there)


def line(hex_here):
    """A step of the cursor."""
    ground = hex_here.get_HexI()
    return sentences.hex_line(
        marks(hex_here), [*map(units.brief, standing(hex_here)), *signs(hex_here)],
        terrain(ground), cover(hex_here), where(hex_here))


def along(ground):
    """What lies on the sides of a hex, a wall or a stream, and where a road leaves it: 'heavy hedge north,
    north-east'. An edge without a word is only drawn."""
    sides = {}
    for side, edges in enumerate(ground.EdgeIs_lss):
        for edge in edges:
            if edge.terrain_key:
                sides.setdefault(edge.terrain_key, []).append(side)
    lines = [sentences.sides(key, map(hexes.SIDES.__getitem__, there)) for key, there in sides.items()]
    return lines + [sentences.sides(TEXTS['road'] % road.terrain_key, (hexes.SIDES[int(side)] for side in road.edges))
                    for road in ground.RoadIs]


def hindrance(ground):
    """How much it takes from a sight that passes over it, as the game's own tool for lines of sight says
    it; at a hundred percent nothing is seen behind it."""
    from hex_game import los_tool
    part = ground.LOS_hindrance[los_tool.TerrainInfoSprite.unit_terrain_index]
    return TEXTS['hindrance'] % round(part * 100) if part else None


def everything(hex_here):
    """The same and more, a line per thing."""
    ground = hex_here.get_HexI()
    return [*filter(None, (
        *map(units.brief, standing(hex_here)), ', '.join(signs(hex_here)),
        terrain(ground), cover(hex_here), *along(ground), hindrance(ground),
        TEXTS['height'] % ground.z,
        *marks(hex_here), hex_here.showing_visible_p() and TEXTS['in_sight'], where(hex_here)))]
