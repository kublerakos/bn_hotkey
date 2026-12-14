from typing import Iterable, override
import time
import argparse

import pynput

from log import log
import common
import game_utils
import os_utils
import data_loader
import farm_base

class FarmPooled(farm_base.Farm):
    def init_config(self, **kwargs) -> None:
        self.rnd = 0
        self.attack_count = 0
        self.battles_fought = 0
        return
    
    def inspect_battlefield(self) -> None:
        if self.battles_fought == 25:
            self.stop()
            return

        self.fighting = False

        # Show last wave
        for _ in range(2):
            game_utils.show_next_wave()
        game_utils.wait_frames(20)
        
        # Check for raptor lord, fight if found
        for i in range(1, 6):
            check = data_loader.context_checks[f"RaptorLordC{i}"]
            assert isinstance(check, common.RectCheck)
            if os_utils.check_any_pixel_in_rect(check):
                log.debug(f"Check `{check}` successful, Raptor Lord found, fighting")
                self.battles_fought += 1
                self.fighting = True
        if not self.fighting:
            log.debug("No Raptor Lord found, skipping this fight...")

    def do_turn_attack_with_mauler(self):
        column = self.rnd % 5 + 2
        game_utils.click_long(f"AR3C{column}")
        game_utils.select_ability(3)
        if self.attack_count % 4 <= 1:
            game_utils.attack(f"ER2C3")
        else:
            game_utils.attack(f"ER1C3")

    def do_turn_skip(self):
        game_utils.click("Pass")

    def _create_fight_sequence(self):
        self.rnd = 0
        self.attack_count = 0
        while True:
            if self.rnd % 5 <= 2:
                self.attack_count += 1
                yield "attack_with_mauler"
            else:
                yield "skip"
            self.rnd += 1
            

    def do_turn_retreat(self):
        game_utils.retreat()

    def get_fight_sequence(self) -> Iterable[str]:
        if self.fighting:
            return self._create_fight_sequence()
        else:
            return ["retreat"]

    @override
    def after_run(self, counter: int) -> None:
        elapsed = time.time() - self._start
        log.info(
            f"Farming finished — stats:\n"
            f">>>> Battles: {counter}\n"
            f">>>> Fought: {self.battles_fought} ({(self.battles_fought / counter) * 100:.2f}%)"
            f">>>> Time: {common.as_time(elapsed)}\n"
        )
        os_utils.stop_screencast()

def parse_arguments():
    parser = argparse.ArgumentParser()
    
    parser.add_argument("-l", "--log-level", type=str, dest="log", 
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], 
        help="Set the log level of the program, logs can be found `./logs/hotkey.log`",
        default="DEBUG"
    )

    return parser.parse_args()

def main():
    args = parse_arguments()
    log.setLevel(args.log)

    data_loader.load_all()
    farm = FarmPooled()

    hotkey = pynput.keyboard.HotKey(
        pynput.keyboard.HotKey.parse("<ctrl>+m"), lambda: farm.stop()
    )

    log.info("Starting farm — press <Ctrl>+M to stop")
    with pynput.keyboard.Listener(on_press=hotkey.press, on_release=hotkey.release) as listener:  # pyright: ignore[reportArgumentType]
        farm.run()

if __name__ == "__main__":
    main()