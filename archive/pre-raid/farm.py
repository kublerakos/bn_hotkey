import asyncio
import sys
import time
import pynput
import argparse
from abc import ABC, abstractmethod

import common
import data_loader
import game_utils
import os_utils
from log import log
from farm_dialog import get_dialog_for_strategy


"""
This module was used pre-raid system, it is now deprecated
"""



# ─────────────────────────────────────────────
#  Farm base class — extend with new strategies
# ─────────────────────────────────────────────


class Farm(ABC):
    """Base class for auto-farm strategies.

    Extension points (override in subclasses):
        * ``init_config()``:
            populate instance attributes (unit names, ability slots, etc.)
        * ``inspect_battlefield()``:
            detect enemies / targets on the board
        * ``get_fight_sequence() -> list[str]``:
            ordered list of strategy names (returned values are passed to
            ``do_strategy()``)
        * ``do_strategy(name, **step_kwargs)``:
            execute a single fighting step

    Lifecycle hooks (all default no-op; override if needed):
        * ``before_run()``, ``after_run(counter: int)``
    """

    # ── Public API ───────────────────────────────

    def stop(self) -> None:
        self._stop = True

    def run(self) -> int:
        self._start = time.time()
        log.setLevel("DEBUG")
        log.info(f"Farm started (strategy: {self.__class__.__name__})")
        self.before_run()

        counter = 0
        try:
            while not self._stop:
                self._loop_iteration(counter)
                counter += 1
        except KeyboardInterrupt:
            log.info("Farm stopped by user (keyboard interrupt)")
        except Exception:
            log.warning(f"Farm exited unexpectedly after {counter} iterations")
            raise
        finally:
            self.after_run(counter)
        return counter

    # ── Abstract hooks (must override) ───────────

    def __init__(self, **kwargs) -> None:
        super().__init__()
        self.init_config(**kwargs)

    @abstractmethod
    def init_config(self, **kwargs) -> None:
        """Initialize instance attributes from kwargs or defaults."""
        raise NotImplementedError

    @abstractmethod
    def inspect_battlefield(self) -> None:
        """Detect the battlefield state. Store results on ``self`` for later strategies."""
        raise NotImplementedError

    @abstractmethod
    def get_fight_sequence(self) -> list[str]:
        """Return fight step names in execution order.

        Each name should have a matching ``do_turn_<name>()`` method.
        """
        raise NotImplementedError

    # ── Abstract hooks (must override if strategy needs custom logic?) ───

    def do_turn(self, name: str) -> None:
        """Dispatch a named fight step. Default routing calls ``do_turn_<name>(**step_kwargs)``."""
        # We want to fail here if it does not exist
        # It's non-existence means implementation is wrong
        method = getattr(self, f"do_turn_{name}")
        log.debug(f"Executing do_turn_{name}")
        method()

    def collect_and_restart(self) -> None:
        game_utils.skip_battle_end(restart=True)

    # ── Lifecycle hooks (default no-op) ──────────

    def before_run(self) -> None:
        log.debug("Running before_run hook")
        game_utils.get_input_priviliges()
        os_utils.try_front_game()
        os_utils.init_screencast()

    def after_run(self, counter: int) -> None:
        elapsed = time.time() - self._start
        sp = getattr(self, "sp", 0)
        log.info(
            f"Farming finished — stats:\n"
            f">>> Battles: {counter}\n"
            f">>>> Time: {common.as_time(elapsed)}\n"
            f">>>> SP earned: {counter * sp}"
        )
        os_utils.stop_screencast()

    # ── Internal orchestration (do NOT override) ─

    def _loop_iteration(self, counter: int):
        log.debug(f"Iteration {counter + 1} starting")

        self.inspect_battlefield()
        game_utils.fight()
        game_utils.wait_for_turn()

        sequence = self.get_fight_sequence()
        log.debug(f"Fight sequence: {sequence}")

        for step_name in sequence:
            if self._stop:
                return
            self.do_turn(step_name)
            result = game_utils.wait_for_turn_or_end_screen()
            if result == "END":
                log.debug("Battle end screen detected, fight is over")
                break

        log.debug("Collecting rewards")
        self.collect_and_restart()
        game_utils.wait_for_fight()


    # ── Dialog-based factory (hooked by strategy dialog) ──────────────

    @classmethod
    def from_dialog(cls):
        """Create an instance by showing the strategy's dedicated config dialog.

        The caller should use this instead of ``__init__`` when CLI arguments
        were *not* supplied explicitly (no ``-c``, ``-f``, ``-o`` on the command
        line).  The dialog is displayed, and values returned there are passed to
        ``init_config(**values)``.

        Returns ``None`` when no Qt framework is available or no dialog is
        registered for this strategy class.
        """

        dlg = get_dialog_for_strategy(cls)
        if dlg is None:
            log.warning(
                f"No dialog registered for strategy '{cls.__name__}'. "
                f"Register it in farm_dialog._STRATEGY_DIALOGS."
            )
            return None
        return cls(**dlg.get_config())  # type: ignore[operator]


# ─────────────────────────────────────────────
#  OneShot — example / reference strategy (migrates existing code)
# ─────────────────────────────────────────────

class OneShot(Farm):
    # -- init ---------------------------------------------------------

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)

    def init_config(self, **kwargs) -> None:
        data_loader.load_all()
        self.CLEANER1 = "AR1C3"
        self.CLEANER2 = "AR1C4"
        self.FARMER = "AR2C3"
        self.ONESHOTTER = "AR1C1"
        self._stop = False
        self.sp = 476
        self.cleaner_start = False
        self.big_wasp_pos = None
        self.cleaner_attack = kwargs.get("cleaner", 1)
        self.farmer_attack = kwargs.get("farmer", 1)
        self.oneshot_attack = kwargs.get("oneshot", 1)

    # -- inspect ------------------------------------------------------

    def inspect_battlefield(self) -> None:
        found = False
        for i in range(1, 6):
            check = data_loader.context_checks[f"WaspC{i}"]
            assert isinstance(check, common.RectCheck), f"WaspC{i} must be RectCheck"
            if os_utils.check_any_pixel_in_rect(check):
                found = True
                self.big_wasp_pos = data_loader.positions[f"ER1C{i}"]
                log.debug(f"Found big wasp at position {i}")
                check_str = data_loader.context_checks[f"StrikerC{i}"]
                assert isinstance(check_str, common.RectCheck), f"StrikerC{i} must be RectCheck"
                if os_utils.check_any_pixel_in_rect(check_str):
                    log.debug(f"No Striker behind big wasp at position {i}")
                    self.cleaner_start = False
                else:
                    log.debug(f"Striker found behind big wasp at position {i}")
                    self.cleaner_start = True
                break
        if not found:
            log.error("Could not find Wasp Warrior, aborting Farm")

    # -- attack strategies --------------------------------------------

    def do_turn_cleaner(self) -> None:
        if game_utils.is_unit_suppressed(self.CLEANER1):
            log.debug(f"Attacking with right Cleaner")
            game_utils.click_long(self.CLEANER2)
        else:
            log.debug(f"Attacking with left Cleaner")
            game_utils.click_long(self.CLEANER1)
        game_utils.select_ability(self.cleaner_attack)
        game_utils.attack("ER1C3")
        os_utils.sleep(0.5)

    def do_turn_farmer(self) -> None:
        log.debug("Attacking with Farming Unit")
        game_utils.click_long(self.FARMER)
        game_utils.select_ability(self.farmer_attack)
        game_utils.attack(self.big_wasp_pos)
        os_utils.sleep(0.5)

    def do_turn_one_shot(self) -> None:
        log.debug("Attacking with One-shotter")
        game_utils.click_long(self.ONESHOTTER)
        game_utils.select_ability(self.oneshot_attack)
        game_utils.attack(self.big_wasp_pos)
        os_utils.sleep(0.5)

    # -- sequence -----------------------------------------------------

    def get_fight_sequence(self) -> list[str]:
        if self.cleaner_start:
            log.debug("Cleaner goes first")
            return ["cleaner", "farmer", "one_shot"]
        else:
            log.debug("One-shot goes first (no striker)")
            return ["one_shot", "cleaner", "farmer"]  # farmer after battle end for XP


# ─────────────────────────────────────────────
#  CLI entry point — stays here for now;
#  future: move to a separate `farm_cli.py`
# ─────────────────────────────────────────────


def parse_arguments():
    parser = argparse.ArgumentParser(description="Battle Nations auto-farm")
    parser.add_argument("-c", "--cleaner", default=None, type=int, choices=[1, 2, 3],
                        help="Ability slot the cleaner attacks with")
    parser.add_argument("-f", "--farmer", default=None, type=int, choices=[1, 2, 3],
                        help="Ability slot the farmer attacks with")
    parser.add_argument("-o", "--oneshot", default=None, type=int, choices=[1, 2, 3],
                        help="Ability slot the one-shotter attacks with")
    return parser.parse_args()


# Track which option flags were on sys.argv _before_ parsing.
# When none are set we show the config dialog; when any is set we use CLI values.
_CLI_FLAG_NAMES = {"-c", "--cleaner", "-f", "--farmer", "-o", "--oneshot"}  # type: ignore[var-annotated]


def _has_cli_flags() -> bool:
    """Return True when at least one farm-specific flag is on the command line."""
    return any(f in _CLI_FLAG_NAMES for f in sys.argv[1:])


def main():
    args = parse_arguments()
    log.debug(f"Parsed arguments: {args}")


    # ── Dialog mode — let each instance pick its settings ─────────────
    dlg = get_dialog_for_strategy(OneShot)
    if dlg is not None:
        farm = OneShot(**dlg.get_config())  # type: ignore[arg-type]
        if farm is None:
            log.warning("Configuration cancelled or no Qt available")
            return
    else:
        log.error(
            "No config dialog registered for 'OneShot'. "
            "Register it in farm_dialog._STRATEGY_DIALOGS or pass CLI flags."
        )
        return

    hotkey = pynput.keyboard.HotKey(
        pynput.keyboard.HotKey.parse("<ctrl>+m"), lambda: farm.stop()
    )

    log.info("Starting farm — press <Ctrl>+M to stop")
    with pynput.keyboard.Listener(on_press=hotkey.press, on_release=hotkey.release) as listener:  # pyright: ignore[reportArgumentType]
        farm.run()


if __name__ == "__main__":
    pass
