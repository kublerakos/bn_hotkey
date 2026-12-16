from contextlib import contextmanager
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


def _log_action(name):
    """Context manager that logs the start and completion of a named action."""
    @contextmanager
    def log_action():
        log.debug(f"--- {name} START ---")
        try:
            yield
        finally:
            log.debug(f"--- {name} END ---")
    return log_action


@_requires_active_game
def retreat():
    with _log_action("Retreat")():
        game_utils.retreat()


@_requires_active_game
def pass_turn():
    with _log_action("Pass Turn")():
        game_utils.click_and_back("Pass")


@_requires_active_game
def target_with_ability_1():
    with _log_action("Target ability 1")():
        game_utils.select_ability(1)
        game_utils.try_set_to_crosshair()


@_requires_active_game
def target_with_ability_2():
    with _log_action("Target ability 2")():
        game_utils.select_ability(2)
        game_utils.try_set_to_crosshair()


@_requires_active_game
def target_with_ability_3():
    with _log_action("Target ability 3")():
        game_utils.select_ability(3)
        game_utils.try_set_to_crosshair()


@_requires_active_game
def skip_battle_end():
    with _log_action("Skip battle end")():
        game_utils.skip_battle_end()


@_requires_active_game
def start_fight():
    with _log_action("Start fight")():
        prev = game_utils.get_pos()
        game_utils.fight()
        game_utils.set_pos(prev)


@_requires_active_game
def show_next_wave():
    with _log_action("Show next wave")():
        prev = game_utils.get_pos()
        game_utils.show_next_wave()
        game_utils.set_pos(prev)


@_requires_active_game
def show_previous_wave():
    with _log_action("Show previous wave")():
        prev = game_utils.get_pos()
        game_utils.show_previous_wave()
        game_utils.set_pos(prev)


@_requires_active_game
def find_general_ashe():
    with _log_action("Looking for General Ashe")():
        game_utils.look_for_enemy("GenAshe")



local_scope = locals().copy()
for name, function in local_scope.items():
    if callable(function) and not name.startswith("_"):
        actions[name] = function
