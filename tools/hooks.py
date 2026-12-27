r"""Check every name the mod and the launcher rely on against the live build, after every update.

    mod\start\start.exe tools\hooks.py
    ... tools\hooks.py --accept                                this build is read: make it the baseline
    ... tools\hooks.py update_txt ControllerMap.process_key   check these names instead
    ... tools\hooks.py --archive                               list the outer CArchive (pl_main lives there)

Two questions per name. Is it still there - and for a function, did it change since the build we
last read? The baseline in reports\hooks_baseline.json holds one stamp per function behind every
name: a hash of what the function does, not its code. After an update this says exactly which
functions to read again with tools\find.py --dis; once read, --accept makes the build the baseline.
A new Python changes every stamp, because it compiles the same source differently.

A name in the form Class.method is matched on that class only; a bare name on every definition of
it. A name that no definition carries but some module uses - an attribute, a constant - counts as
present. The comparison with the decompiled 1.1.10 source is shown too, but only as a measure of how
far that source can still be trusted as a reading aid.

The last line names the functions no module but their own mentions. The game may never call such
a function, and then nobody notices when it breaks: measure it in the running game before relying
on it. A hint only, because a call from inside the same module is not seen.

Exit status 1 if a name is gone, a function changed since the baseline, or a name is new on the list
and its functions were never accepted: without a stamp the next change would pass unseen.
"""
import collections
import hashlib
import json
import os
import sys

import find
import game
import items
import sentences

# What the mod patches, calls or reads, and what the brief says the next phases will use.
HOOKS = [
    # launcher
    'BOC.setup', 'BOC.teardown', 'get_GEI_early', 'set_value', 'load_fmod_dlls',
    'send_crash_package', 'window_size_min_p', 'gen_new_save_game_folder', 'build_CampaignI',
    'get_scens_folder_name', 'get_scen_filename', 'load_scen_descrip',
    'lkup_InterfaceCl_by_filename_ext', 'change_InterfaceI', 'get_last_saved_game_foldername',
    'set_fmod_core_system', 'submit_bug_report',
    # dialogs and story
    'ModalInterface.__init__', 'ModalInterface.update_txt', 'ModalInterface.update_title',
    'get_title_txt', 'update_history_txt', 'StoryChoiceBox', 'gen_and_prep_ChoicesColI',
    'DialogBox.gen_and_prep_ChoicesColI', 'DialogChoicesCol', 'ModalInterface.die',
    'ModalInterface.get_ControllerMapI', 'GameCommand.choose_choice', 'ChoiceCommand.choose_choice',
    'ChoiceModalControllerMap.process_choice_n', 'OnTheFlyDialogChoiceButton.do_action',
    'DialogBox.do_action', 'enabled_p', 'GameSprite.gen_disabled_txt', 'GT_MessageBox.__init__',
    'GT_OKBox.__init__', 'GT_YesNoBox.__init__', 'GT_AbortRetryIgnore.__init__',
    'warn_skip_videos_f', 'get_WidgetIs', 'mouse_over_txt',
    'collect_choices_content_and_captions', 'StoryInk', 'TextBoxCommandTextBox', 'continue_choice_p',
    'TextBox.update_caption', 'raw_caption', 'TextBox.update_image', 'raw_image', 'image_filename', 'ModalCommandImageTextBoxSprite.add_StoryPortraitI',
    'MessageBoxCommand.gen_MessageBoxI', 'get_initial_arg_vals', 'Hex.add_ArrowSpriteI',
    'NonHexArrowCommand.execute', 'NonHexArrowCommandMixIn.cleanup_args',
    'SpriteChainMixIn.inject_SpriteChainAddInI', 'human_owned_p', 'get_MapViewI',
    'get_selected_USIs', 'get_selected_USIs_HSI', 'get_map_xy',
    'GameDisplay.draw_MsgI_early_to_GDI', 'VideoMessageSprite', 'HexSprite',
    # messages the game puts up and takes away again
    'MessageSprite.__init__', 'MessageSprite.get_txt', '_gen_and_set_auto_die_delay_ms',
    'auto_die_delay_ms', 'moving_f', 'title_txt', 'ModelObjI', 'get_RefI',
    'MessageOverUnitSprite.get_UnitI', 'MCMessageSprite.get_USI', 'NuMoraleStateSprite.get_USI',
    'UnitAttrChangeSprite', 'format_verbose_txt', 'get_verbose_txt', 'CombatConditionsCol.__init__',
    'get_sample_TargetI', 'calc_net_change_val',
    'gen_and_post_tmp_MsgI_over', 'DelayedSpriteEvent.GDI_process', 'PlayerRoundMessageSprite',
    'MultiLineSpriteChainSprite.__init__', 'ScenSplashScrn', 'NewsReel', 'lkup_scen_splash_info',
    'gen_sprite_calls',
    # text on its way to the screen
    'FontSprite.get_txt', 'MessageSprite', 'gen_txt', 'gen_mouse_over_txt', 'gen_disabled_txt',
    'get_fail_txt', 'get_pass_txt', 'estimate_f',
    # keys
    'process_key', 'Controller.get_active_ControllerMapI', 'SettingsControllerMap',
    'PLTacControllerMap', 'ChoiceModalControllerMap', 'YesNoModalControllerMap',
    'SimKeystrokeEvent', 'key_mapping_lkup', 'gt_key_name', 'allow_keys_p', 'mods_order',
    # screens as lists
    'get_candidate_moused_over_SpriteIs', 'GameDisplay.get_ViewIs', 'get_active_SpriteIs',
    'get_OnScrnI_draw_rect', 'calc_SurfaceI_group_draw_rect', 'gen_mouse_over_title_txt',
    'GameSprite.process_MouseLeftButtonDownEveI', 'ButtonMixIn.process_MouseLeftButtonUpEveI',
    'LabeledInputRow', 'get_InputWidgetI', 'get_LabelSpriteI', 'PickListMultiLabelChoiceWidget',
    'AidModelWidget', 'EditButtonSprite', 'pay_cost_for_p', 'get_AidEditWidgetI',
    'get_AidAttrValSpriteI', 'get_AidUnitContainerSpriteI', 'PortraitRootSprite', 'CharacterSheetView',
    'UnitMindSetIs', 'get_unit_mindset_level_n', 'slogan', 'UnitMindSetsWheelSprite',
    'InactiveUnitMindSetMsg', 'MainPortraitNameInputField', 'get_final_user_txt',
    *sentences.TEXTS['ailments'], 'HeaderMixIn', 'ScrollableImageView',
    'OOAViewButtonRoot', 'get_UnitIs_for_OOAModalI', 'get_PortraitStatusMsgI',
    'PLMainInterScenarioButtonRoot', 'ContinueYourJourneyButton.gen_image_filename',
    'TextInputField.process_keydown', 'get_PortraitPickRowI', 'get_InsigniaPickMatrixI', 'edit_mode_p',
    'PickMixIn.find_selected_PickSpriteI', 'get_PickSpriteIs', 'selectable_p',
    'CharacterSheetMediumPortraitSprite.turn_on_selected', 'PickMedallionInsigniaMixIn.turn_on_selected',
    'MainMenuDeleteSaveGamePickListFileButton', 'SliderRoot', 'get_SliderHandleI', 'SliderHandle.drag_by_mouse',
    'TextInputField', 'CheckBox', 'LabelValPairSprite', 'MainMenuLoadPickListFileButton',
    *items.NAMES, *items.KNOWN['pages'].values(), *(name for kind in ('hidden', 'back', 'texts') for name in items.KNOWN[kind]),
    # pictures with text
    'TopicsView', 'get_NavButtonIs', 'get_TopicContainerSpriteI', 'get_WrappedI', 'GameSprite.get_image_folder_path',
    'TopicPickSprite.do_action', 'image_full_path', 'AidViewCheatSheetSpriteI', 'AidViewCheatSheetSprite',
    'UnitMindSetDiamondMouseOverBackdropSprite.gen_image_filename', 'get_curr_image_style_ext',
    'get_curr_stories_folder_path', 'gen_unit_mindset_mouse_over_status_str', 'inactive_p',
    # menus and pick lists
    'PickListChoiceWidgetMixIn.turn_on_selected', 'get_curr_pick_val',
    'MainMenuLoadCamPickListChoice', 'ScrollableLoadSaveGamePickList', 'ScrollableLoadCamPickList',
    # events
    'GameEngineListener.notify', 'listener_priority_n', 'register_ListenerI', 'consume_event_queue',
    'BarkEvent', 'NuGameTurnEvent', 'NuPlayerRoundEvent', 'NuImpulseEvent',
    'PlayerStateChangeEvent', 'UnitMindsetChangeAttrEvent', 'UnitFowStatusChangeAttrEvent',
    'UnitRevealEvent', 'UnitDestroyedEvent', 'AttacksSufferedThisGameTurnEvent',
    'CombatFatigueEvent', 'RallyModEvent', 'InterfaceStartedEvent', 'InterfaceQuitEvent',
    # units and orders
    'UnitSpecialActionButton', 'gen_mouse_over_hotkey_method_name',
    'preview_action', 'chk_MCI_show_action_icon_and_probability', 'UnitSelectionSprite',
    'immersive_hidden_bark_p', 'get_name_and_rank_for_user', 'get_enemy_name_for_user',
    # fog of war, map and line of sight
    'fow_status_levels', 'get_fow_status', 'get_revealed_UnitIs', 'ObserverI_identified_p',
    'get_terrain_keys', 'get_adj_HexIs', 'calc_hex_dist', 'calc_reachable_HexIs', 'LOS_clear_p',
    'calc_visible_enemy_HexIs', 'calc_shootable_HexIs_for_grp', 'find_HexIs_in_LOS',
    # lists, walking to a far hex, cover
    'MapView.set_waypoint', 'get_waypoint_HSIs', 'get_UnitHidingSpriteI', 'show_HidingSpriteI_p',
    'get_permit_fire_condition', *sentences.TEXTS['states'], 'gen_bestpath_legal_p_fn', 'calc_bestpath', 'legal_move_p', 'get_MapObjectiveIs', 'lkup_intrinsic_cover_name',
    'lkup_net_cover_name_rel_to_attacking_UnitI',
    # the battlefield: the cursor is the game's mouse
    'MapView.process_mouse_over', 'HexSprite.process_mouse_over', 'UnitSprite.process_mouse_over',
    'get_HSI', 'OffScrnI_xy_to_DisplayScrnI_xy', 'MapView.process_MouseRightButtonUpEveI',
    'PortraitRootSprite.process_MouseLeftButtonUpEveI', 'get_SmallPortraitSpriteI', 'get_RefI_draw_rect',
    'MapView.get_HSI_from_OffScrnI_xy', 'get_HUDI', 'cleanup_after_mouse_over', 'update_moused_over_HSI',
    'DrawPad.update_moused_over_SpriteI', 'MapView.chk_GUII_locked_on_click_and_warn_p',
    'PLTacControllerMap.general_cancel', 'find_ScenSplashScrnI', 'PLTacScenarioInterface',
    'get_human_PlayerI', 'human_p', 'LdrI_p', 'suppress', 'get_OwnerI', 'get_MapObjectiveI', 'lkup_vps',
    'LOS_hindrance', 'TerrainInfoSprite', 'get_curr_game_turn_n', 'TitleSpriteI', 'get_immediate_org_name_for_user', 'find_immediate_OrgI_LdrI', 'get_rank_n', 'TargetCursorI', 'MCMessageSpriteI', 'get_MCI',
    'GUII_locked_p', 'VCsButton_selected_p', 'get_surround_HSIs',
    'EdgeIs_lss', 'RoadIs', 'any_selected_special_action_p', 'marker_showing_p', 'showing_visible_p', 'get_alive_USIs',
    'ObserverI_revealed_p', 'calc_revealed_EnemyIs', 'find_threatening_revealed_enemy_HexIs',
    'get_ArrowSpriteI', 'vps_descrip', 'get_active_LdrI', 'activatable_p', 'spent_p', 'orders_n',
    'lkup_psy_name_by_morale_n', 'player_character_p', 'get_immediate_OrgI', 'get_final_game_turn_n',
    'show_UnitInfoDisplayI', 'hide_UnitInfoDisplayI', 'AttrCombatDisplaySprite', 'actor_p',
    '_UnitChangeFacingEveEleC.ModelI_commit_the_req', 'get_facing', 'gen_label_txt', 'gen_val_txt', 'ProbabilitySpriteI', 'get_probability_n', 'VCsRootButton',
    'SpecialActionsRowI', 'SpecialActionsRowSecondaryI', 'special_action_state', 'get_hotkey_name_for_user',
    # the lists of a round: what a shot is expected to do, who can reach whom, orders by list
    'gen_UnitsPlanCI', 'calc_estimated_DamageEveIs', 'restore_firefight_conditions', 'get_combat_PlanCI',
    'get_raw_AttackIs', 'hard_AttackI_by_WpnI_p', 'DamageHeaderCombatDisplaySprite.gen_val_txt',
    'estimate_overall_to_damage_perc', 'poss_p', 'shoot_poss_any_TargetI_p', 'fow_uncertain_p',
    'full_cautious_alive_p', 'lkup_action_state', 'gen_InteractionHUDI', 'cleanup_HUDI', 'get_special_action_state',
    'find_special_action_ButtonI_by_state', 'HSM_labels', 'TurnStatusDisplayButton',
    'primary_game_turn_might_be_done_if_pass_p', 'curr_PlayerI_end_player_round', 'surround_HexIs', 'user_nickname',
    # what the game says with a picture
    'UncertainSpriteI', *sentences.TEXTS['clouds'], 'MovingIconSprite.show_p', 'targeted_by_friendly_support_p',
    'get_TerrainOverlayIs', 'DestroyedI_f', 'DestroyedUnitI_f', 'get_active_unit_mindset_tags',
    'get_LeadershipDisplayI', 'get_PointLdrSmallPortraitSpriteI', 'calc_status_txt', 'AidedSprite.show_p',
    'TargetCursorMsg', 'show_map_xy_p',
    # how the game itself loads the layer, start/socks.py and plugin.py
    'httplib2', 'init_sentry_sdk', 'pop_report_message',
    # films, and screens still to come
    'VideoSprite.update_closed_captions', 'closed_captions_p', 'ClosedCaption',
    'VideoSprite.__init__', 'calc_time_elapsed_seconds', 'VideoSprite.paused_p',
    'MapView.process_UnitActionCommitEveI', 'get_PlanCI', 'get_action_state', 'op1', 'op2', 'hidden_p', 'get_sample_AttackerI',
    'assault_p', 'smoke_p',
    'RevealedStatusMessageSprite', 'VideoSprite.playing_p', 'VideoSprite.get_curr_ClosedCaptionI', 'BoCopediaView',
    # the classes the text file has words for
    *sentences.TEXTS['unit_changes'],
]


BASELINE = os.path.join(find.BASE, 'reports', 'hooks_baseline.json')


def stamp(code):
    """A function as sixteen hex digits: the same as long as it does the same."""
    return hashlib.sha1(repr(find.fingerprint(code)).encode()).hexdigest()[:16]


def main(args):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    data, places = find.modules()
    wants = game.python_version()
    if args[:1] == ['--archive']:  # the loose items of the outer archive: pl_main lives there
        for name, (kind, where, length, _) in data.loose.items():
            print('%s  %-24s offset %-10d %d bytes' % (kind, name, where, length))
        return 0

    accept = '--accept' in args
    args = [a for a in args if a != '--accept']
    with open(BASELINE, encoding='utf-8') as f:
        baseline = json.load(f)
    taken = {'release': find.release(data, places), 'python': wants, 'names': {}}

    trees = {m: list(find.loop(find.codeobject(data, places[m]))) for m in sorted(places)}
    used = {m: find.identifiers(tree[0][1]) for m, tree in trees.items()}
    total = collections.Counter()
    bad = 0
    alone = []  # functions no module but their own mentions: the game may never call them
    for entry in args or HOOKS:
        tail = entry.split('.')
        defs = [(m, p, c) for m, tree in trees.items() for p, c in tree
                if p.split('.')[-len(tail):] == tail]
        functions = [(m, p, c) for m, p, c in defs if c.co_flags & 0x1]
        if len(tail) > 1 and not defs:  # Class.method the class inherits: is the class there?
            owner = sorted({m for m, tree in trees.items() for p, _ in tree
                            if p.split('.')[-1] == tail[-2]})
            print('%-7s %-44s %s' % ('OK' if owner else 'GONE', entry,
                                     'inherits  ' + ', '.join(owner) if owner else ''))
            bad += not owner
            continue
        where = sorted({m for m, _, _ in defs}) or sorted(m for m, names in used.items()
                                                           if tail[-1] in names)
        shown = ', '.join(where[:3]) + (' (+%d)' % (len(where) - 3) if len(where) > 3 else '')
        if not where:
            bad += 1
            print('GONE    %-44s' % entry)
            continue
        if not functions:
            kind = 'class' if defs else 'used'
            print('OK      %-44s %-6s %s' % (entry, kind, shown))
            continue
        if not any(tail[-1] in names for m, names in used.items() if m not in where):
            alone.append(entry)
        verdicts = collections.Counter(find.matches_source(m, p, c) for m, p, c in functions)
        total.update(verdicts)
        live = {'%s:%s' % (m, p): stamp(c) for m, p, c in functions}
        taken['names'][entry] = live
        before = baseline['names'].get(entry)  # None: just put on the list, so not yet accepted
        changed = sorted(k for k in live.keys() | (before or {}).keys()
                         if live.get(k) != (before or {}).get(k))
        bad += bool(changed)
        print('%-7s %-44s %3d def, %d changed, %d differ from the old source  %s'
              % ('NEW' if before is None else 'CHANGED' if changed else 'OK', entry, len(functions), len(changed),
                 verdicts[False], shown))
        for key in changed if before is not None else ():
            print('          %s: %s' % ('changed' if key in live and key in before else
                                        'new' if key in live else 'removed', key))

    print('\n%d modules, %d names checked, release %s on Python %s'
          % (len(places), len(args or HOOKS), taken['release'], wants))
    print('baseline: release %s on Python %s' % (baseline['release'], baseline['python']))
    print('against the 1.1.10 source: %d functions match, %d differ, %d not comparable'
          % (total[True], total[False], total[None]))
    # That is how a player's game loads the layer: it looks for a module it does not have, start/socks.py.
    asks = 'socks' in data.code('httplib2').co_names and 'socks' not in data.toc
    print('the game still looks for the module that brings in the layer: %s' % asks)
    bad += not asks
    print('names gone, changed or not in the baseline: %d' % bad)
    print('mentioned by no module but their own, so maybe never run by the game: %s'
          % (', '.join(alone) or 'none'))
    if accept and not args:
        with open(BASELINE, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(taken, f, indent=1, sort_keys=True)
        print('baseline replaced by this build')
        return 0
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
