"""Distance and direction between two hexes, in the game's own geometry. Pure: no game needed.

A hex is (column, row) as the map files and the engine count them: from zero, top left. The hexes
are flat-topped and every odd column sits half a hex lower. Distance is the engine's own rule, cube
coordinates as in its flat_top_to_cube_coordinates; the offsets are those of its
calc_angle_between_map_xys. The words are ours, from texts.json, and this is the one place a
direction is put into words, so the layer and the map tool cannot disagree about where north-east is.

Measured against the running game with tools\\map_check.py. The engine's own angle runs clockwise
from east; ours runs clockwise from north, as a compass does. Assumed, not measured: the top of the
map is north.
"""
import math

from sentences import TEXTS

COMPASS = TEXTS['compass']  # eight, clockwise from north
SIDES = [COMPASS[eighth] for eighth in (0, 1, 3, 4, 5, 7)]  # of a hex, as the game numbers them, from north
METRES_PER_HEX = 50


def cube(column, row):
    z = row - (column - (column & 1)) // 2
    return column, -column - z, z


def distance(here, there):
    """How many hexes apart, as the engine counts them."""
    return max(abs(a - b) for a, b in zip(cube(*here), cube(*there), strict=True))


def bearing(here, there):
    """Degrees clockwise from north, from the centre of one hex to the centre of the other."""
    east = math.sqrt(3) * (there[0] - here[0])
    south = 2 * (there[1] - here[1]) + (there[0] & 1) - (here[0] & 1)
    return math.degrees(math.atan2(east, -south)) % 360


def compass(here, there):
    """The compass word for that bearing, or None for the hex itself."""
    if tuple(here) == tuple(there):
        return None
    return COMPASS[round(bearing(here, there) / 45) % 8]


def where(here, there):
    """'4 hexes north-east', or 'here': distance and direction as one phrase."""
    if tuple(here) == tuple(there):
        return TEXTS['here']
    count, word = distance(here, there), compass(here, there)
    return TEXTS['one_hex'] % word if count == 1 else TEXTS['hexes'] % (count, word)
