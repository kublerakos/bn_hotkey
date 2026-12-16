import os
import time
from typing import List

from pynput import keyboard, mouse

import common
import data_loader
from log import log
import os_utils
import math

m_controller = mouse.Controller()
k_controller = keyboard.Controller()

FRAME_TIME = 1 / (os_utils.get_refresh_rate() * 0.9)
MODIFIERS = [keyboard.Key.alt, keyboard.Key.ctrl, keyboard.Key.shift, keyboard.Key.cmd]
CONFIGURED_WAIT_TIME = 1

SCALED_POS_DISTANCE_X = 154
SCALED_POS_DISTANCE_Y = 77
SCALED_POS_DISTANCE = common.Vector2(SCALED_POS_DISTANCE_X, SCALED_POS_DISTANCE_Y)


def release_all_modifiers():
    global k_controller
    for key in MODIFIERS:
        k_controller.release(key)


def wait_frames(amount=1):
    time.sleep(FRAME_TIME * amount)


def get_pos():
    global m_controller
    ret = os_utils.to_scaled(m_controller.position)
    assert not isinstance(ret, int)
    return ret


def set_pos(pos):
    global m_controller
    if isinstance(pos, common.Rect):
        log.debug(f"Setting mouse position to Rect '{pos}' -> {pos.center()}")
        m_controller.position = pos.center()
    elif isinstance(pos, tuple) and len(pos) == 2:
        log.debug(f"Setting mouse position to coordinates {pos}")
        m_controller.position = (int(pos[0]), int(pos[1]))
    elif isinstance(pos, str):
        named_pos = data_loader.positions[pos].center()
        log.debug(f"Setting mouse position to named rect '{pos}' -> {(int(named_pos[0]), int(named_pos[1]))}")
        m_controller.position = (int(named_pos[0]), int(named_pos[1]))
    else:
        log.error(f"Position {pos} is not matching expected types (expected Rect, tuple, or str)!")


def move_pos(delta):
    curr_pos = get_pos()
    target = (delta[0] + curr_pos[0], delta[1] + curr_pos[1])
    log.debug(f"Moving mouse from {curr_pos} by {delta} -> {target}")
    set_pos(target)

def smooth_set_pos(pos, max_distance = 25):
    global m_controller
    target_pos = None
    if isinstance(pos, tuple) and len(pos) == 2:
        target_pos = pos
    elif isinstance(pos, common.Rect):
        target_pos = pos.center()
    elif isinstance(pos, list):
        target_pos = tuple(pos)
    elif isinstance(pos, str):
        target_pos = data_loader.positions[pos].center()
    else:
        log.error(f"Position {pos} is not matching expected types (expected Rect, tuple, list, or str)!")
        raise ValueError

    start_pos = get_pos()
    log.debug(f"Smooth move started: {start_pos} -> {target_pos}")

    curr_pos = start_pos
    diff = [target_pos[i] - curr_pos[i] for i in range(2)]
    steps = 0
    while any(abs(i) > 5 for i in diff):
        diff = [target_pos[i] - curr_pos[i] for i in range(2)]
        length = math.sqrt(diff[0] ** 2 + diff[1] ** 2)
        distance = min(max_distance, length)
        delta = [distance * diff[0] / length, distance * diff[1] / length]
        move_pos(delta)
        steps += 1
        wait_frames(1)
        curr_pos = get_pos()

    log.debug(f"Smooth move completed in {steps} steps")


def _get_crosshair():
    places = [  # Bottom left wide part of Crosshair
        data_loader.context_checks["CrosshairMiddle"],
        data_loader.context_checks["CrosshairFront"],
        data_loader.context_checks["CrosshairBack"],
    ]

    crosshair_pos = os_utils.check_any_pixels(places) # pyright: ignore[reportArgumentType]
    return crosshair_pos


def try_set_to_crosshair():
    wait_frames(10)
    crosshair_pos = _get_crosshair()
    if crosshair_pos is not None:
        log.debug("Crosshair found")
        target_x = crosshair_pos[0] + 45
        target_y = crosshair_pos[1] - 25
        set_pos((target_x, target_y))
        return True
    else:
        fallback_name = "CrosshairFront"
        fallback = data_loader.positions[fallback_name].center()
        log.debug(f"No crosshair found, falling back to {fallback_name}")
        set_pos(fallback)
        return False


def click(pos=None):
    if pos is not None:
        pos_label = f" '{pos}'" if isinstance(pos, str) else f" {pos}" if isinstance(pos, common.Rect) else ""
        set_pos(pos)
        log.debug(f"Clicking at position{pos_label} -> {get_pos()}")
    else:
        log.debug("Clicking at current position")
    wait_frames()
    m_controller.press(mouse.Button.left)
    wait_frames()
    m_controller.release(mouse.Button.left)
    wait_frames()


def click_long(pos=None):
    if pos is not None:
        pos_label = f" '{pos}'" if isinstance(pos, str) else f" {pos}" if isinstance(pos, common.Rect) else ""
        set_pos(pos)
        log.debug(f"Long-clicking at position{pos_label} -> {get_pos()}")
    else:
        log.debug("Long-clicking at current position")
    wait_frames()
    m_controller.press(mouse.Button.left)
    os_utils.sleep(0.05)
    m_controller.release(mouse.Button.left)
    os_utils.sleep(0.05)


def drag(pos):
    if pos is None:
        log.warning("Tried dragging to None — this results in a click instead")
        return
    log.debug(f"Drag started from {get_pos()} -> {pos}")
    os_utils.sleep(0.05)
    m_controller.press(mouse.Button.left)
    wait_frames()
    smooth_set_pos(pos)
    m_controller.release(mouse.Button.left)
    os_utils.sleep(0.05)
    log.debug("Drag completed")


def click_and_back(pos):
    prev_pos = get_pos()
    click(pos)
    set_pos(prev_pos)
    log.debug(f"Click-and-back: restored to {prev_pos}")


def click_and_target(pos):
    click(pos)
    try_set_to_crosshair()


def select_ability(num: int):
    wait_frames(5)
    if num == 1:
        pos = data_loader.positions["AfterW0A0"].center()
        log.debug("Selecting ability slot 1 (weapon 1, ability 1)")
        click(pos)

    elif num == 2:
        check = data_loader.context_checks["W2Check1"]
        assert isinstance(check, common.RectCheck)
        if os_utils.check_any_pixel_in_rect(check):
            log.debug("Selecting ability slot 2 (weapon 2, ability 1)")
            click(data_loader.positions["AfterW1A1"].center())
        else:
            log.debug("Selecting ability slot 2 (weapon 1, ability 2)")
            click(data_loader.positions["AfterW0A1"].center())

    elif num == 3:
        check1 = data_loader.context_checks["W3Check1"]
        check2 = data_loader.context_checks["W3Check2"]
        check3 = data_loader.context_checks["W2Check1"]
        assert isinstance(check1, common.RectCheck)
        assert isinstance(check2, common.RectCheck)
        assert isinstance(check3, common.RectCheck)

        if os_utils.check_any_pixel_in_rect(check1):
            log.debug("Selecting ability slot 3 (weapon 3, ability 1)")
            click(data_loader.positions["AfterW2A2"].center())
        elif os_utils.check_any_pixel_in_rect(check2) or os_utils.check_any_pixel_in_rect(check3):
            log.debug("Selecting ability slot 3 (weapon 2, ability 2)")
            click(data_loader.positions["AfterW1A2"].center())
        else:
            log.debug("Selecting ability slot 3 (weapon 1, ability 3)")
            click(data_loader.positions["AfterW0A2"].center())


def check_redo_battle_on():
    check = data_loader.context_checks["RedoBattleOn"]
    assert isinstance(check, common.PixelCheck), f"Redo Battle check must be a `PixelCheck`"
    if not os_utils.check_pixel(check):
        log.debug("Redo-Battle not enabled, clicking the toggle")
        click("RedoBattle")


def skip_battle_end(restart=False):
    prev = get_pos()
    if restart:
        check_redo_battle_on()
    log.debug("Skipping battle results / SP earned screen")

    click("Okay1")
    wait_frames(20)

    rank_found = False
    for i in range(1, 6):
        check = data_loader.context_checks[f"Rank{i}"]
        assert isinstance(check, common.PixelCheck), f"`check: {check}` needs to be a `PixelCheck`, not `RectCheck`!"
        if os_utils.check_pixel(check):
            log.debug(f"Clicked Okay2 (Rank {i})")
            click(f"Okay2R{i}")
            rank_found = True
            break

    if not rank_found:
        log.debug("Could not find any rank button on the battle end screen, battle end without SP earned")
    
    set_pos(prev)


def attack(pos):
    wait_frames(10)
    crosshair = _get_crosshair()
    if crosshair is not None:
        log.debug(f"Attacking with crosshair")
        set_pos(crosshair)
        drag(pos)
        click()
    else:
        log.debug(f"Attacking without crosshair")
        click(pos)


def wait_for_fight():
    log.debug("Waiting for fight button to appear...")
    wait_frames(10)
    check = data_loader.context_checks["CanFight"]
    assert isinstance(check, common.PixelCheck), f"Suppression check must be a `PixelCheck`"
    while not os_utils.check_pixel(check):
        os_utils.sleep(0.1)
    log.debug("Fight button appeared")


def fight():
    log.debug("FIGHT button clicked")
    click_long("Fight")


def is_unit_suppressed(unit_pos):
    click_long(unit_pos)
    check = data_loader.context_checks[unit_pos + "Supp"]
    assert isinstance(check, common.RectCheck), f"Suppression check must be a `RectCheck`"
    suppressed = os_utils.check_any_pixel_in_rect(check)
    log.debug(f"Unit '{unit_pos}' suppression status: {'SUPPRESSED' if suppressed else 'OK'}")
    return suppressed


def is_loading_screen():
    check = data_loader.context_checks["Loadscreen"]
    assert isinstance(check, common.RectCheck), f"Loading Screen check must be a `RectCheck`"
    is_loading = os_utils.check_any_pixel_in_rect(check)
    if is_loading:
        log.debug("Loading screen detected")
    return is_loading


def wait_for_loading_screen():
    log.debug("Waiting for loading screen to disappear...")
    check = data_loader.context_checks["Loadscreen"]
    assert isinstance(check, common.RectCheck), f"Loading Screen check must be a `RectCheck`"
    while os_utils.check_any_pixel_in_rect(check):
        os_utils.sleep(0.1)
    log.debug("Loading screen gone")


def is_my_turn():
    check = data_loader.context_checks["Turn"]
    assert isinstance(check, common.RectCheck), f"Turn check must be a `RectCheck`"
    return os_utils.check_any_pixel_in_rect(check)


def wait_for_turn():
    log.debug("Waiting for turn cue...")
    check = data_loader.context_checks["Turn"]
    assert isinstance(check, common.RectCheck), f"Turn check must be a `RectCheck`"
    while not os_utils.check_any_pixel_in_rect(check):
        os_utils.sleep(0.1)
    log.debug("Turn cue detected")


def wait_for_turn_or_end_screen():
    log.debug("Waiting for turn cue or end screen to appear...")
    turn_check = data_loader.context_checks["Turn"]
    assert isinstance(turn_check, common.RectCheck), f"Turn check must be a `RectCheck`"
    end_check = data_loader.context_checks["EndScreen"]
    assert isinstance(end_check, common.PixelCheck), f"End Screen check must be a `PixelCheck`"

    turn = os_utils.check_any_pixel_in_rect(turn_check)
    end = os_utils.check_pixel(end_check)

    while not turn and not end:
        turn = os_utils.check_any_pixel_in_rect(turn_check)
        end = os_utils.check_pixel(end_check)
        os_utils.sleep(0.1)

    if turn:
        log.debug("Turn cue detected")
        return "TURN"
    else:
        log.debug("End screen detected")
        return "END"


def is_end_screen():
    check = data_loader.context_checks["EndScreen"]
    assert isinstance(check, common.PixelCheck), f"End Screen check must be a `PixelCheck`"
    return not os_utils.check_pixel(check)


def wait_for_end_screen():
    log.debug("Waiting for end screen to appear...")
    check = data_loader.context_checks["EndScreen"]
    assert isinstance(check, common.PixelCheck), f"End Screen check must be a `PixelCheck`"
    while not os_utils.check_pixel(check):
        os_utils.sleep(0.1)
    log.debug("End screen displayed")


def show_next_wave():
    log.debug("Showing next wave")
    click_long("WaveNext")


def show_previous_wave():
    log.debug("Showing previous wave")
    click_long("WavePrev")


def show_last_wave():
    log.debug("Showing last wave")
    for _ in range(5):
        click_long("WaveNext")


def show_first_wave():
    log.debug("Showing first wave")
    for _ in range(5):
        click_long("WavePrev")


def retreat():
    pos = get_pos()
    click_long("Retreat1")
    wait_frames(35)
    click_long("Retreat1")
    set_pos(pos)


def check_for_enemy(check: common.Check | str) -> bool:
    if isinstance(check, str):
        check = data_loader.context_checks[check]

    found = False
    if isinstance(check, common.PixelCheck):
        for column in [-2,-1,0,1,2]:
            pixel = check.pixel + (SCALED_POS_DISTANCE * column)
            if os_utils.check_pixel(common.PixelCheck(pixel, check.color, check.tolerance)):
                log.debug(f"Searched enemy found at column {column + 3}")
                found = True
    elif isinstance(check, common.RectCheck):
        for column in [-2,-1,0,1,2]:
            rect = check.rect.translate(SCALED_POS_DISTANCE * column)
            if os_utils.check_any_pixel_in_rect(common.RectCheck(rect, check.color, check.tolerance)):
                log.debug(f"Searched enemy found at column {column + 3}")
                found = True
    else:
        log.debug(f"`{check}` does not match PixelCheck or RectCheck")
        log.error("Something went wrong")
        raise
    return found


def look_for_enemy(check: common.Check | str) -> None:
    show_last_wave()
    wait_frames(20)
    while not check_for_enemy(check):
        fight()
        wait_for_turn()
        retreat()
        wait_for_end_screen()
        skip_battle_end(restart=True)
        wait_for_fight()
        show_last_wave()
        wait_frames(20)


def get_input_priviliges():
    # TODO try to use input portal so we can wait to get access
    set_pos(get_pos())
    log.debug("Input privileges obtained (mouse position refreshed)")
