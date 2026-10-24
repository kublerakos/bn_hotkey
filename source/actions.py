from pynput import mouse
from log import log
import game_utils  
import os_utils

actions = {}

def _requires_active_game(f):
    def check_for_active_game(*args, **kwargs):
        if os_utils.is_game_active():
            f(*args, **kwargs)
        else:
            if os_utils.is_game_running():
                log.info("Game window was not active on hotkey activate, skipping action")
            else:
                log.info("Game is not running, terminating hotkey")
                raise KeyboardInterrupt
    return check_for_active_game

@_requires_active_game
def retreat():
    game_utils.click("Retreat1")
    game_utils.wait_frames(50)
    game_utils.click_and_back("Retreat1")
    log.info("Retreating")

@_requires_active_game
def pass_turn():
    game_utils.click_and_back("Pass")
    log.info("Passing turn")

@_requires_active_game
def target_with_ability_1():
    game_utils.select_ability(1)
    game_utils.try_set_to_crosshair()
    log.info("Targeting with ability 1")

@_requires_active_game
def target_with_ability_2():
    game_utils.select_ability(2)
    game_utils.try_set_to_crosshair()
    log.info("Targeting with ability 2")

@_requires_active_game
def target_with_ability_3():
    game_utils.select_ability(3)
    game_utils.try_set_to_crosshair()
    log.info("Targeting with ability 3")

@_requires_active_game
def skip_battle_end():
    game_utils.skip_battle_end()
    log.info("Skipping battle end screen")

@_requires_active_game
def start_fight():
    prev = game_utils.get_pos()
    game_utils.fight()
    game_utils.set_pos(prev)
    log.info("Starting fight")

local_scope = locals().copy()
for name, function in local_scope.items():
    if callable(function) and not name.startswith("_"):
        actions[name] = function