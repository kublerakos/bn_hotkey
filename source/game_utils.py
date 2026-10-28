from logging import debug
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
        log.debug(f"Setting mouse position to {pos}")
        m_controller.position = pos.center()
    if isinstance(pos, tuple) and len(pos) == 2:
        log.debug(f"Setting mouse position to {pos}")
        m_controller.position = pos
    elif isinstance(pos, str):
        pos = data_loader.positions[pos].center()
        log.debug(f"Setting mouse position to {pos}")
        m_controller.position = (int(pos[0]), int(pos[1]))
    else:
        log.error(f"Position {pos} is not matching expected types!")

def move_pos(delta):
    curr_pos = get_pos()
    target = (delta[0] + curr_pos[0], delta[1] + curr_pos[1])
    log.debug(f"Move mouse from {curr_pos} to {target}")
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
        log.error(f"Position {pos} is not matching expected types!")
        raise ValueError
    
    start_pos = get_pos()
    log.debug(f"Smooth setting mouse position to {target_pos}")

    curr_pos = start_pos
    diff = [target_pos[i] - curr_pos[i] for i in range(2)]
    log.debug(diff)
    while any([abs(i) > 5 for i in diff]):
        diff = [target_pos[i] - curr_pos[i] for i in range(2)]
        length = math.sqrt((diff[0] ** 2) + (diff[1] ** 2))
        distance = min(max_distance, length)
        delta = [distance * diff[0] / length, distance * diff[1] / length]
        move_pos(delta)
        wait_frames(1)
        curr_pos = get_pos()

def _get_crosshair():
    places = [ # Bottom left wide part of Crosshair
        data_loader.context_checks["CrosshairMiddle"],
        data_loader.context_checks["CrosshairFront"],
        data_loader.context_checks["CrosshairBack"],
    ]
    for item in places:
        assert(isinstance(item, common.PixelCheck))
    crosshair_pos = os_utils.check_any_pixels(places) # pyright: ignore[reportArgumentType]
    return crosshair_pos

def try_set_to_crosshair():
    wait_frames(10)
    crosshair_pos = _get_crosshair()
    if crosshair_pos is not None:
        log.info("Crosshair found, setting position to crosshair")
        set_pos((crosshair_pos[0] + 45, crosshair_pos[1] - 25))
        return True
    else:
        log.info("No crosshair found, setting position to enemy front row")
        set_pos(data_loader.positions["CrosshairFront"].center())
        return False

def click(pos=None):
    if pos is not None:
        set_pos(pos)
        wait_frames()
    log.debug(f"Clicking at {get_pos()}")
    m_controller.press(mouse.Button.left)
    wait_frames()
    m_controller.release(mouse.Button.left)
    wait_frames()

def click_long(pos=None):
    if pos is not None:
        set_pos(pos)
        os_utils.sleep(0.1)
    log.debug(f"Clicking at {get_pos()}")
    m_controller.press(mouse.Button.left)
    os_utils.sleep(0.1)
    m_controller.release(mouse.Button.left)
    os_utils.sleep(0.1)

def drag(pos, frames=1):
    if pos is None:
        log.warning("Tried dragging to same place, which results in click")
        return
    log.debug(f"Dragging to {get_pos()}")
    wait_frames(16)
    m_controller.press(mouse.Button.left)
    wait_frames(16)
    smooth_set_pos(pos)
    m_controller.release(mouse.Button.left)
    wait_frames(16)

def click_and_back(pos):
    prev_pos = get_pos()
    click(pos)
    set_pos(prev_pos)

def click_and_target(pos):
    click(pos)
    try_set_to_crosshair()

def select_ability(num: int):
    if num == 1:
        click(data_loader.positions["AfterW0A0"].center())

    if num == 2:
        check = data_loader.context_checks["W2Check1"]
        assert(isinstance(check, common.RectCheck))
        if os_utils.check_any_pixel_in_rect(check):
            log.info("Found ability in weapon 2")
            click(data_loader.positions["AfterW1A1"].center())
        else:
            log.info("Found ability in weapon 1")
            click(data_loader.positions["AfterW0A1"].center())

    
    if num == 3:
        check1 = data_loader.context_checks["W3Check1"]
        check2 = data_loader.context_checks["W3Check2"]
        check3 = data_loader.context_checks["W2Check1"]
        assert(isinstance(check1, common.RectCheck))
        assert(isinstance(check2, common.RectCheck))
        assert(isinstance(check3, common.RectCheck))
        # In the third weapon
        if os_utils.check_any_pixel_in_rect(check1):
            log.info("Found ability in weapon 3")
            click(data_loader.positions["AfterW2A2"].center())
        # In the second weapon: either 2 ability in weapon 1 or weapon 2
        elif os_utils.check_any_pixel_in_rect(check2) or os_utils.check_any_pixel_in_rect(check3):
            log.info("Found ability in weapon 2")
            click(data_loader.positions["AfterW1A2"].center())
        else:
            log.info("Found ability in weapon 1")
            click(data_loader.positions["AfterW0A2"].center())

def check_redo_battle_on():
    check = data_loader.context_checks["RedoBattleOn"]
    assert isinstance(check, common.PixelCheck), f"Redo Battle check must be a `PixelCheck`"
    if not os_utils.check_pixel(check):
        click("RedoBattle")

def skip_battle_end(restart=False):
    if restart:
        check_redo_battle_on()
    click("Okay1")
    wait_frames(20)
    for i in range(1,6):
        check = data_loader.context_checks[f"Rank{i}"]
        assert isinstance(check, common.PixelCheck), f"`check: {check}` needs to be a `PixelCheck`, not `RectCheck`!"
        if (os_utils.check_pixel(check)):
            click(f"Okay2R{i}")
            break

def attack(pos):
    crosshair = _get_crosshair()
    if crosshair is not None:
        set_pos(crosshair)
        drag(pos)
        click()
    else:
        click(pos)

def wait_for_fight():
    wait_frames(10)
    check = data_loader.context_checks["CanFight"]
    assert isinstance(check, common.PixelCheck), f"Suppression check must be a `PixelCheck`"
    while not os_utils.check_pixel(check):
        os_utils.sleep(0.1)
        log.debug("Waiting to fight")

def fight():
    click_long("Fight")

def is_unit_suppressed(unit_pos):
    click_long(unit_pos)
    check = data_loader.context_checks[unit_pos + "Supp"]
    assert isinstance(check, common.RectCheck), f"Suppression check must be a `RectCheck`"
    return os_utils.check_any_pixel_in_rect(check)

def is_loading_screen():
    check = data_loader.context_checks["Loadscreen"]
    assert isinstance(check, common.RectCheck), f"Loading Screen check must be a `RectCheck`"
    return os_utils.check_any_pixel_in_rect(check)

def wait_for_loading_screen():
    check = data_loader.context_checks["Loadscreen"]
    assert isinstance(check, common.RectCheck), f"Loading Screen check must be a `RectCheck`"
    while os_utils.check_any_pixel_in_rect(check):
        os_utils.sleep(0.1)
        log.debug("Waiting for loading screen")

def is_my_turn():
    check = data_loader.context_checks["Turn"]
    assert isinstance(check, common.RectCheck), f"Turn check must be a `RectCheck`"
    return os_utils.check_any_pixel_in_rect(check)

def wait_for_turn():
    check = data_loader.context_checks["Turn"]
    assert isinstance(check, common.RectCheck), f"Turn check must be a `RectCheck`"
    while not os_utils.check_any_pixel_in_rect(check):
        os_utils.sleep(0.1)
        log.debug("Waiting for turn")

def wait_for_turn_or_end_screen():
    turnCheck = data_loader.context_checks["Turn"]
    assert isinstance(turnCheck, common.RectCheck), f"Turn check must be a `RectCheck`"
    endCheck = data_loader.context_checks["EndScreen"]
    assert isinstance(endCheck, common.PixelCheck), f"Turn check must be a `PixelCheck`"

    turn = os_utils.check_any_pixel_in_rect(turnCheck)
    end = os_utils.check_pixel(endCheck)
    while not turn and not end:
        turn = os_utils.check_any_pixel_in_rect(turnCheck)
        end = os_utils.check_pixel(endCheck)
        os_utils.sleep(0.1)
        log.debug("Waiting for end screen or turn")
    if turn:
        return "TURN"
    else:
        return "END"
    

def is_end_screen():
    check = data_loader.context_checks["EndScreen"]
    assert isinstance(check, common.PixelCheck), f"End Screen check must be a `PixelCheck`"
    return not os_utils.check_pixel(check)

def wait_for_end_screen():
    check = data_loader.context_checks["EndScreen"]
    assert isinstance(check, common.PixelCheck), f"End Screen check must be a `PixelCheck`"
    while not os_utils.check_pixel(check):
        os_utils.sleep(0.1)
        log.debug("Waiting for end screen")

def get_input_priviliges():
    set_pos(get_pos())