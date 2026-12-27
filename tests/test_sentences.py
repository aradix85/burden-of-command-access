"""The lines the layer composes for what the game writes on the map, and the hook they hang on,
without a game. Which method shows which text is measured in the running game; see
reports/haken.md."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'mod'))
import hook  # noqa: E402
import sentences  # noqa: E402

TEXTS = {'up': 'up', 'down': 'down',
         'unit_changes': {'MoraleChangeSprite': 'morale', 'OrdersNChangeSprite': 'orders',
                          'BolsterSprite': 'bolster'}}


def test_a_hooked_method_runs_unchanged_and_then_tells_what_it_showed():
    told = []

    class Dialog:
        def update(self, text, loud=False):
            return 'shown ' + text

    hook.after(Dialog, 'update', lambda dialog, result, text, loud=False: told.append(
        (result, text, loud)))
    assert Dialog().update('Turn 2', loud=True) == 'shown Turn 2'
    assert told == [('shown Turn 2', 'Turn 2', True)]


def test_a_fault_in_the_telling_does_not_reach_the_game_and_is_kept_for_the_bridge(capsys):
    class Dialog:
        def update(self, text):
            return 'shown'

    del hook.faults[:]
    hook.after(Dialog, 'update', lambda dialog, result, text: 1 / 0)
    assert Dialog().update('x') == 'shown'
    assert hook.faults == [('Dialog', 'update', 'ZeroDivisionError: division by zero')]
    assert 'ZeroDivisionError' in capsys.readouterr().err
    del hook.faults[:]


def test_what_has_to_happen_first_runs_before_the_method_and_a_fault_there_is_kept_too(capsys):
    order = []

    class Dialog:
        def die(self):
            order.append('the game')

    hook.before(Dialog, 'die', lambda dialog: order.append('the layer'))
    Dialog().die()
    assert order == ['the layer', 'the game']
    hook.before(Dialog, 'die', lambda dialog: 1 / 0)
    Dialog().die()
    assert order[2:] == ['the layer', 'the game'] and len(hook.faults) == 1
    del hook.faults[:]


def test_a_fault_of_the_game_itself_is_not_swallowed():
    class Dialog:
        def update(self, text):
            raise RuntimeError('the game broke')

    hook.after(Dialog, 'update', lambda *anything: None)
    try:
        Dialog().update('x')
    except RuntimeError:
        return
    raise AssertionError('the game\'s own error was swallowed')


def test_a_title_comes_before_its_text_and_a_name_before_what_stands_above_the_unit():
    assert sentences.message('1Squad', 'TOO FAR', 'Move closer.') == '1Squad: TOO FAR. Move closer.'
    assert sentences.message('Lt. Wilson', None, '"Move up!"') == 'Lt. Wilson: "Move up!"'
    assert sentences.message(None, '', 'Allied Leader Round') == 'Allied Leader Round'
    assert sentences.message('1Squad', None, '  <- HIDING') == '1Squad: HIDING'
    assert sentences.message('1Squad', None, ' ') is None


def test_a_title_alone_is_named_only_when_the_name_says_more():
    assert sentences.message('Lt. Wilson', 'Lt. Wilson Out of Action!', '') == (
        'Lt. Wilson Out of Action!')
    assert sentences.message('GE Lt 1stPlt', 'Lt 1stPlt Out of Action!', '') == (
        'GE Lt 1stPlt: Lt 1stPlt Out of Action!')


def test_two_texts_that_belong_together_get_one_full_stop_between_them():
    assert sentences.titled('Confirm', 'Under enemy fire') == 'Confirm. Under enemy fire'
    assert sentences.titled("1. I'm direct.", 'Directness +1') == "1. I'm direct. Directness +1"
    assert sentences.titled('Move here', 'here') == 'Move here. here'
    assert sentences.titled('Yes <y>', None) == 'Yes <y>'


def test_a_title_goes_before_a_text_that_does_not_say_what_the_thing_is():
    assert sentences.named('Men Victory Conditions', 'Scripted by events.') == (
        'Men Victory Conditions. Scripted by events.')
    assert sentences.named('Start a Scenario', 'Scenarios') == 'Scenarios'
    assert sentences.named('Help', None) == 'Help' and sentences.named(None, 'Quit') == 'Quit'


def test_a_line_of_a_screen_is_the_thing_its_state_and_what_the_game_says_of_it():
    assert sentences.explained('Unit Bases, on', 'Show a base.') == 'Unit Bases, on. Show a base.'
    assert sentences.explained('Quit', None) == 'Quit'
    assert sentences.explained('Next, selected', 'NEXT') == 'Next, selected'


def test_an_arrow_names_the_button_it_points_at_unless_its_text_does_already():
    assert sentences.pointed('Stand by.', 'end leader round button') == (
        'Stand by. end leader round button')
    assert sentences.pointed('2- Rally Button, Right-click.', 'rally button') == (
        '2- Rally Button, Right-click.')


def test_a_change_names_the_unit_what_changed_and_by_how_much():
    assert sentences.unit_change('1Squad/2Plt', 'MoraleChangeSprite', -2, '2', TEXTS) == (
        '1Squad/2Plt: morale -2')
    assert sentences.unit_change('1Squad/2Plt', 'MoraleChangeSprite', 1, '', TEXTS) == (
        '1Squad/2Plt: morale +1')
    assert sentences.unit_change('1Squad/2Plt', 'MoraleChangeSprite', 0, '0', TEXTS) == (
        '1Squad/2Plt: morale 0')


def test_a_change_carries_the_word_the_game_writes_behind_it_but_not_twice():
    assert sentences.unit_change('1Squad', 'OrdersNChangeSprite', -1, '1 <- From Morale Loss',
                                 TEXTS) == '1Squad: orders -1, From Morale Loss'
    assert sentences.unit_change('1Squad', 'BolsterSprite', 2, '2 <- Bolster!', TEXTS) == (
        '1Squad: bolster +2')


def test_a_change_the_game_shows_as_a_word_alone_is_that_word():
    assert sentences.unit_change('1Squad', 'UnitTiredChangeSprite', -1, 'Rested! ', TEXTS) == (
        '1Squad: Rested!')


def test_a_change_the_game_shows_as_a_question_mark_gives_its_direction_and_no_number():
    assert sentences.unit_change('GE Squad', 'MoraleChangeSprite', -2, '?', TEXTS) == (
        'GE Squad: morale down')
    assert sentences.unit_change('GE Squad', 'BolsterSprite', 6, '? <- Bolster!', TEXTS) == (
        'GE Squad: bolster up')


def test_a_kind_of_change_the_text_file_does_not_know_is_heard_by_its_class():
    assert sentences.unit_change('GE Squad', 'BrandNewSprite', 1, '1', TEXTS) == (
        'GE Squad: BrandNewSprite +1')


def test_an_own_unit_says_what_it_can_do_and_only_then_how_it_bears_up():
    assert sentences.unit('1Squad/2Plt', selected=True, left='3 orders', idle=False, shown=[], morale='Fierce',
                          suppression=0) == '1Squad/2Plt, selected, 3 orders, fierce'
    assert sentences.unit('Lt. Wilson', selected=False, left='spent', idle=False, shown=['tired'], morale='Shaken',
                          suppression=4) == 'Lt. Wilson, spent, tired, shaken, suppression 4'
    assert 'not this round' in sentences.unit('2Squad', False, '1 order', True, [], 'Fierce', 0)


def test_one_is_counted_in_other_words_than_more():
    assert [sentences.counted('orders', number) for number in (0, 1, 3)] == ['0 orders', '1 order', '3 orders']


def test_a_platoon_says_its_strength_then_what_it_stands_against_and_leaves_out_what_is_not_so():
    assert sentences.group('1st Platoon', 4, 3, 5, 2, 2) == \
        '1st Platoon, 4 units, 3 can still act, against 5 enemies, the nearest at 2 hexes, ' \
        'the enemy can fire at 2 of them'
    assert sentences.group('2nd Platoon', 1, 1, 0, 7, 0) == '2nd Platoon, 1 unit, the nearest enemy at 7 hexes'
    assert sentences.group('2nd Platoon', 1, 1, 0, None, 0) == '2nd Platoon, 1 unit, no enemy in sight'


def test_a_chance_is_said_as_roughly_as_the_meter_shows_it():
    assert [sentences.chance(chance) for chance in (0, 0.34, 0.97)] == [
        'about 0 percent', 'about 30 percent', 'about 100 percent']


def test_a_row_of_the_card_is_label_value_and_explanation():
    assert sentences.row('Below', '- - ', None) == 'Below --'
    assert sentences.row('Effective Str', '- - - ', None) == 'Effective Str ---'
    assert sentences.row('Suppress', 0, 'Keeps heads down.') == 'Suppress 0. Keeps heads down.'
    assert sentences.row('Win Initiative Chance', '', None) == 'Win Initiative Chance'


def test_terrain_leaves_out_plain_ground_under_something_and_what_has_no_word():
    assert sentences.terrain(['shell_holes', 'woods_light', 'grass']) == 'shell holes, woods light'
    assert sentences.terrain(['woods', 'marsh']) == 'woods, marsh'
    assert sentences.terrain(['', 'smoke_heavy', 'grass']) == 'smoke heavy'  # a squad fell there
    assert sentences.terrain(['', 'grass']) == 'grass'


def test_an_enemy_says_what_the_game_shows_of_him():
    assert sentences.enemy('GE Squad', False, 'Shaken') == 'GE Squad, shaken'
    assert sentences.enemy('GE Squad', True, 'Cowering') == 'GE Squad, spent, cowering'
    assert sentences.terrain(['grass']) == 'grass'


def test_a_hex_says_first_what_can_be_done_and_last_where_it_is():
    assert sentences.hex_line(['in reach'], ['Lt. Wilson, spent', None], 'woods', 'medium cover',
                              '2 hexes south') == 'in reach, Lt. Wilson, spent, woods, medium cover, 2 hexes south'
    assert sentences.hex_line([], [], 'grass', None, None) == 'grass'


def test_an_order_names_its_key_and_a_game_title_loses_its_colon():
    assert sentences.order('Change Facing:', None, 'C', 'Turn the unit.') == 'Change Facing, c. Turn the unit.'
    assert sentences.order('CREEP', 'Lt. Wilson', 'Z', None) == 'CREEP, Lt. Wilson, z'
    assert sentences.order('Rest', None, '', None) == 'Rest'


def test_a_name_is_said_in_full_and_a_name_of_ones_own_stays_as_it_is():
    assert [sentences.in_full(name) for name in (
        '1Squad/2Plt', '2MGSqd/ Wpn', '(acting) Lt Unnamed!', 'LtCol Moore', 'GE 1st/3rdPlt_2', 'GE Lt 1stPlt',
        'GE MG42 HMG', 'Hellcats', 'Sdkfz 222', 'Sherman(75)', '.50cal', 'UK 6pdr AT')] == [
            '1st Squad of the 2nd Platoon', '2nd Machine Gun Squad', '(acting) Lieutenant Unnamed!',
            'Lieutenant Colonel Moore', 'German 1st Squad of the 3rd Platoon', 'German Lieutenant of the 1st Platoon',
            'German MG42 heavy machine gun', 'Hellcats', 'armoured car Sdkfz 222', 'Sherman 75',
            '.50 caliber machine gun', 'British 6-pounder anti-tank gun']


def test_a_designers_working_name_becomes_what_the_unit_is_with_its_number():
    assert sentences.numbered('UStank 2', 'Sherman(75)') == '2nd Sherman 75'
    assert sentences.numbered('A 1 3', '1Squad/3Plt') == '1st Squad of the 3rd Platoon'
    assert sentences.numbered('Uk 1 4', 'Sect') == 'Section 1 4'
    assert [sentences.numbered('Gun %d' % n, 'Gun') for n in (11, 12, 21, 23)] == ['11th Gun', '12th Gun', '21st Gun', '23rd Gun']


def test_men_are_named_by_who_leads_them():
    assert sentences.led_by('1st Squad of the 2nd Platoon', 'Lieutenant Wilson', False) == "Wilson's 1st Squad"
    assert sentences.led_by('Hellcats', '(acting) Sergeant Grant', False) == "Grant's Hellcats"
    assert sentences.led_by('1st Squad of the 1st Platoon', 'Captain Unnamed!', True) == 'your 1st Squad'
