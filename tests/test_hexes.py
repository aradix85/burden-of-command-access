"""Hex geometry without a game. That it agrees with the engine is measured through the bridge and
written down in reports/kaart.md; this keeps the rules it was measured with from drifting."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import hexes  # noqa: E402

# The six neighbours of a hex in an even column, and of one in an odd column, which sits lower.
EVEN = {(4, 3): 'north', (5, 3): 'north-east', (5, 4): 'south-east',
        (4, 5): 'south', (3, 4): 'south-west', (3, 3): 'north-west'}
ODD = {(5, 3): 'north', (6, 4): 'north-east', (6, 5): 'south-east',
       (5, 5): 'south', (4, 5): 'south-west', (4, 4): 'north-west'}


def test_every_neighbour_is_one_hex_away_in_its_own_direction():
    for there, word in EVEN.items():
        assert (hexes.distance((4, 4), there), hexes.compass((4, 4), there)) == (1, word)
    for there, word in ODD.items():
        assert (hexes.distance((5, 4), there), hexes.compass((5, 4), there)) == (1, word)


def test_distance_is_the_same_both_ways_and_counts_columns_and_rows():
    assert hexes.distance((0, 0), (0, 7)) == 7
    assert hexes.distance((0, 0), (6, 0)) == 6
    assert hexes.distance((2, 5), (9, 1)) == hexes.distance((9, 1), (2, 5))


def test_due_east_and_west_exist_although_no_neighbour_lies_there():
    assert hexes.compass((2, 3), (8, 3)) == 'east'
    assert hexes.compass((8, 3), (2, 3)) == 'west'


def test_where_is_one_phrase():
    assert hexes.where((4, 4), (4, 4)) == 'here'
    assert hexes.where((4, 4), (4, 3)) == '1 hex north'
    assert hexes.where((5, 1), (17, 6)) == '12 hexes south-east'
