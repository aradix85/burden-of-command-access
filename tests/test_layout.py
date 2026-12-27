"""The reading order of what a recogniser finds on an image. The pages here are made up; the shapes
are those of the game's own: a newspaper, a table, a journal, a poster."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import layout  # noqa: E402

LETTER = 5  # the width of one, on a page where a line is 10 high


def page(*lines):
    return [(text, x, y, len(text) * LETTER, 10) for text, x, y in lines]


def test_columns_of_prose_come_one_after_the_other_between_heading_and_foot():
    assert layout.paragraphs(page(
        ('A HEADING THAT RUNS ACROSS BOTH OF THE COLUMNS BELOW IT', 0, 0),
        ('The first column has lines that', 0, 30), ('and the second column stands at', 170, 30),
        ('are long enough to be prose and', 0, 42), ('the same height as the first one', 170, 42),
        ('not cells.', 0, 54), ('but comes after it.', 170, 54),
        ('A line at the foot of the page that belongs to neither of them', 0, 90))) == [
            'A HEADING THAT RUNS ACROSS BOTH OF THE COLUMNS BELOW IT',
            'The first column has lines that are long enough to be prose and not cells.',
            'and the second column stands at the same height as the first one but comes after it.',
            'A line at the foot of the page that belongs to neither of them']


def test_a_long_table_comes_row_by_row_and_every_row_stands_by_itself():
    assert layout.paragraphs(page(
        ('Pass the round', 0, 0), ('spacebar', 110, 0),
        ('Scroll the map', 0, 14), ('arrow keys', 110, 14),
        ('Toggle the grid', 0, 28),
        ('Officer orders', 0, 42), ('see above', 110, 42),
        ('Cancel', 0, 56), ('esc', 110, 56))) == [
            'Pass the round; spacebar', 'Scroll the map; arrow keys', 'Toggle the grid',
            'Officer orders; see above', 'Cancel; esc']


def test_a_name_goes_with_the_lines_beside_it():
    assert layout.paragraphs(page(
        ('Movement: 1', 110, 0), ('Trenches', 0, 14), ('Cover: 45%', 110, 14), ('Sight: 0%', 110, 28),
        ('Movement: 0', 110, 100), ('Orchard', 0, 114), ('Cover: 30%', 110, 114), ('Sight: 5%', 110, 128))) == [
            'Trenches; Movement: 1, Cover: 45%, Sight: 0%',
            'Orchard; Movement: 0, Cover: 30%, Sight: 5%']


def test_names_that_stand_apart_around_one_box_share_it():
    assert layout.paragraphs(page(
        ('Heavy Forest', 0, 0), ('Movement: 1/0/0', 110, 14), ('Medium Forest', 0, 25),
        ('Cover: 45/30/0', 110, 26), ('Sight: none', 110, 38), ('Light Forest', 0, 50))) == [
            'Heavy Forest, Medium Forest, Light Forest; Movement: 1/0/0, Cover: 45/30/0, Sight: none']


def test_the_numbers_the_map_shows_on_its_hexes_are_left_out_and_a_plus_or_minus_is_not():
    assert layout.paragraphs(page(
        ('Dirt Road', 0, 0), ('6,7', 60, 0), ('Movement: 1', 110, 0),
        ('Flanking', 0, 60), ('++', 110, 60))) == ['Dirt Road; Movement: 1', 'Flanking; ++']


def test_a_label_a_little_above_its_neighbour_is_not_said_of_it():
    """In the game the squad under 'FLANKED!' was, and not the lieutenant beside it."""
    assert layout.paragraphs(page(
        ('FLANKED!', 80, 0), ('Lt Dearborn', 0, 14), ('German rifles', 80, 40))) == [
            'FLANKED!', 'Lt Dearborn', 'German rifles']


def test_narrow_prose_beside_short_labels_is_not_torn_into_rows():
    assert layout.paragraphs(page(
        ('Chain of', 0, 0), ('An officer in', 80, 0),
        ('Command', 0, 12), ("a squad's chain", 80, 12),
        ('First', 0, 24), ('of command must', 80, 24),
        ('Second', 0, 36), ('spend an order.', 80, 36)))[-1] == (
            "An officer in a squad's chain of command must spend an order.")


def test_three_names_beside_three_values_are_not_paired_even_when_they_are_level():
    """On the game's terrain table each of these values holds for all three, in that order."""
    assert layout.paragraphs(page(
        ('Roadblock', 0, 0), ('Movement: 0', 110, 0),
        ('Hedge', 0, 14), ('Cover: 30/0/30', 110, 14),
        ('Fence', 0, 28), ('Sight: 20/20/35', 110, 28))) == [
            'Roadblock, Hedge, Fence; Movement: 0, Cover: 30/0/30, Sight: 20/20/35']


def test_the_foot_of_a_page_right_under_its_columns_belongs_to_neither():
    assert layout.paragraphs(page(
        ('The first column has lines that', 0, 0), ('and the second column stands at', 170, 0),
        ('are long enough to be prose too', 0, 12), ('the same height as the first one', 170, 12),
        ('YANK, the army weekly, is published by the branch office of the army', 0, 25))) == [
            'The first column has lines that are long enough to be prose too',
            'and the second column stands at the same height as the first one',
            'YANK, the army weekly, is published by the branch office of the army']


def test_an_hour_in_the_margin_of_a_journal_starts_an_entry_with_what_stands_beside_it():
    assert layout.paragraphs(page(
        ('0200', 0, 0), ('Orders received to attack in the morning, and to hold', 30, 0),
        ('the hill.', 30, 12),
        ('0230', 0, 24), ('The second battalion is told that it stays in reserve', 30, 24),
        ('0315', 0, 36), ('All companies are ready.', 30, 36))) == [
            '0200 Orders received to attack in the morning, and to hold the hill.',
            '0230 The second battalion is told that it stays in reserve',
            '0315 All companies are ready.']


def test_a_span_of_hours_and_two_hours_on_one_line_keep_their_event():
    assert layout.paragraphs(page(
        ('0001 - 0705', 0, 0), ('The battalion moves to the hill in the dark.', 100, 0),
        ('1700', 0, 24), ('1745', 40, 24), ('The guns fire again at the town.', 100, 24)))[0] == (
            '0001 - 0705 The battalion moves to the hill in the dark.')


def test_a_loose_dash_between_an_hour_and_its_event_is_passed_over():
    assert layout.paragraphs(page(
        ('0957', 0, 0), ('-', 25, 0), ('The command post moved forward.', 45, 0))) == [
            '0957 The command post moved forward.']


def test_a_heading_far_in_from_the_line_above_it_stands_by_itself():
    assert layout.paragraphs(page(
        ('Capture two objectives (0 so far).', 0, 0), ('Minor Victory', 130, 12),
        ('Capture three objectives (0 so far).', 0, 24))) == [
            'Capture two objectives (0 so far).', 'Minor Victory', 'Capture three objectives (0 so far).']


def test_the_mark_of_a_point_goes_with_its_point():
    assert layout.paragraphs(page(
        ('a.', 0, 0), ('Never underestimate the enemy, who is always', 30, 0), ('awake.', 30, 12),
        ('(2)', 0, 24), ('Bring warm food to the men in the line.', 30, 24))) == [
            'a. Never underestimate the enemy, who is always awake.',
            '(2) Bring warm food to the men in the line.']


def test_a_heading_in_the_middle_belongs_to_what_follows():
    """On the picture with the levels of victory the range of one level went to the next."""
    assert layout.paragraphs(page(
        ('Major Defeat', 70, 0), ('Friendly casualties between 39% and 100%.', 0, 12),
        ('Minor Defeat', 70, 24), ('Friendly casualties between 29% and 39%.', 0, 36))) == [
            'Major Defeat', 'Friendly casualties between 39% and 100%.',
            'Minor Defeat', 'Friendly casualties between 29% and 39%.']


def test_wider_white_parts_paragraphs_that_end_in_a_full_line():
    assert layout.paragraphs(page(
        ('The first paragraph fills its last line up', 0, 0), ('to the edge, as can happen on some pages', 0, 12),
        ('The second paragraph follows after a white', 0, 30), ('line that is not as high as a whole one is', 0, 42))) == [
            'The first paragraph fills its last line up to the edge, as can happen on some pages',
            'The second paragraph follows after a white line that is not as high as a whole one is']


def test_white_across_the_whole_page_goes_before_columns():
    assert layout.paragraphs(page(
        ("Stern's Round", 0, 0), ('Stern activates at least one squad of his own platoon.', 100, 0),
        ("Enemy's Round", 0, 60), ('The enemy does the same with one of his leaders.', 100, 60))) == [
            "Stern's Round", 'Stern activates at least one squad of his own platoon.',
            "Enemy's Round", 'The enemy does the same with one of his leaders.']


def test_a_short_line_ends_a_paragraph_and_a_cut_word_is_whole_again():
    assert layout.paragraphs(page(
        ('The company marched all night and reach-', 0, 0),
        ('ed the A-', 0, 12),
        ('T guns.', 0, 24),
        ('In the morning it rested behind the hill', 0, 36))) == [
            'The company marched all night and reached the A-', 'T guns.',
            'In the morning it rested behind the hill']


def test_the_points_of_a_list_stay_apart():
    assert layout.paragraphs(page(
        ('1) One order to move.', 0, 0), ('2) Two orders to shoot.', 0, 12))) == [
            '1) One order to move.', '2) Two orders to shoot.']


def test_a_heading_further_to_the_right_still_comes_before_what_is_below_it():
    assert layout.paragraphs(page(
        ('CAUTION PREVENTS', 100, 0), ('Caution', 20, 60),
        ('A reachable hex is searched by the men that you send.', 0, 80))) == [
            'CAUTION PREVENTS', 'Caution', 'A reachable hex is searched by the men that you send.']


def test_what_was_hardly_recognised_and_what_holds_no_letter_is_left_out():
    assert layout.paragraphs([('Aj0n', 0, 0, 20, 10, 0.4), ('-----', 0, 20, 15, 10, 0.99),
                              ('Fifth Army', 0, 40, 50, 10, 0.8),
                              ('Mortars move up the road', 0, 80, 110, 10, 0.99)]) == [
                                  'Fifth Army', 'Mortars move up the road']


def test_lines_that_wait_for_each_other_do_not_stop_the_reading():
    slanted = page(('one', 0, 0), ('two', 10, 4), ('three', 20, 0), ('four', 40, 4))
    assert sorted(' '.join(layout.paragraphs(slanted)).replace(';', '').split()) == [
        'four', 'one', 'three', 'two']


def test_a_photograph_with_a_word_on_a_wall_gives_nothing():
    assert layout.paragraphs([]) == []
    assert layout.paragraphs(page(('HOTEL', 0, 0), ('5', 0, 12))) == []
    for alone in ('Reachable Hexes', 'In Motion', 'WARNING'):
        assert layout.paragraphs(page((alone, 0, 0))) == [alone]
