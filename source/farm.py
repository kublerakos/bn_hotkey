import pynput
import data_loader, game_utils, os_utils
from common import RectCheck
from log import log

class Farm():
    def __init__(self) -> None:
        data_loader.load_all()
        self.HEAVY1 = "AR1C3"
        self.HEAVY2 = "AR1C4"
        self.SANDWORM = "AR1C5"
        self.TO_FARM = "AR2C3"
        self.heavy_start = False
        self.big_wasp_pos = None

    def _start_battle(self):
        game_utils.fight()

    def _inspect_battlefield(self):
        found = False
        for i in range(1,6):
            check = data_loader.context_checks[f"WaspC{i}"]
            assert isinstance(check, RectCheck), f"Wasp Check must be a `RectCheck`"
            if os_utils.check_any_pixel_in_rect(check):
                found = True
                self.big_wasp_pos = data_loader.positions[f"ER1C{i}"]
                log.debug(f"Found big wasp at {i}")
                check = data_loader.context_checks[f"StrikerC{i}"]
                assert isinstance(check, RectCheck), f"Wasp Check must be a `RectCheck`"
                if os_utils.check_any_pixel_in_rect(check):
                    log.debug("Found striker behind it")
                    self.heavy_start = False
                else:
                    log.debug("No Striker behind it")
                    self.heavy_start = True
                break
        if not found:
            log.error("Could not find Wasp Warrior, aborting Farm")

    def _fight(self):
        if self.heavy_start:
            self._fight_heavy_start()
        else:
            self._fight_sandworm_start()
    
    def _collect_and_restart(self):
        game_utils.skip_battle_end(True)

    def _fight_heavy_start(self):
        self._attack_with_heavy()
        game_utils.wait_for_turn()
        self._attack_with_farmer()
        if game_utils.wait_for_turn_or_end_screen() == "TURN":
            self._attack_with_sandworm()

    def _fight_sandworm_start(self):
        self._attack_with_sandworm()
        game_utils.wait_for_turn()
        self._attack_with_heavy()

    def _attack_with_heavy(self):
        if (game_utils.is_unit_suppressed(self.HEAVY1)):
            log.debug("Attacking with middle Heavy")
            game_utils.click_long(self.HEAVY2)
        else:
            log.debug("Attacking with side Heavy")
            game_utils.click_long(self.HEAVY1)
        game_utils.attack("ER1C3")

    def _attack_with_sandworm(self):
        log.debug("Attacking with Sandworm")
        game_utils.click_long(self.SANDWORM)
        game_utils.attack(self.big_wasp_pos)
    
    def _attack_with_farmer(self):
        log.debug("Attacking with Farming Unit")
        game_utils.click_long(self.TO_FARM)
        game_utils.attack(self.big_wasp_pos)

    def run(self):
        """
        Board is set up the following way:
        [-] [-] [H] [H] [S]
        [-] [-] [F] [-] [-]
            [-] [-] [-]
        
        Where 
            - H is Heavy, 
            - S is Sandworm Drill,
            - F is the unit to be farmed with (attacks)
        """

        os_utils.try_front_game()
        os_utils.init_screencast()
        log.setLevel("DEBUG")

        os_utils.sleep(3)

        while True:
            self._inspect_battlefield()
            self._start_battle()
            game_utils.wait_for_turn()
            self._fight()
            game_utils.wait_for_end_screen()
            self._collect_and_restart()
            game_utils.wait_for_loading_screen()

def stop():
    os_utils.stop_screencast()
    raise KeyboardInterrupt

if __name__ == "__main__":
    hotkey = pynput.keyboard.HotKey(pynput.keyboard.HotKey.parse("<ctrl>+m"), stop)
    with pynput.keyboard.Listener(on_press=hotkey.press, on_release=hotkey.release) as listener: # pyright: ignore [reportArgumentType]
        Farm().run()