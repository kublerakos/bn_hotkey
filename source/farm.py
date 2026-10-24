import pynput
import data_loader, game_utils, os_utils
from common import RectCheck
from log import log
from Xlib.error import ConnectionClosedError

class OneShot():
    def __init__(self) -> None:
        data_loader.load_all()
        self.CLEANER1 = "AR1C3"
        self.CLEANER2 = "AR1C4"
        self.ONESHOTTER = "AR1C1" # To not block vision
        self.FARMER = "AR2C3"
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
            self._fight_cleaner_start()
        else:
            self._fight_one_shot_start()
    
    def _collect_and_restart(self):
        game_utils.skip_battle_end(True)

    def _fight_cleaner_start(self):
        self._attack_with_cleaner()
        game_utils.wait_for_turn()
        self._attack_with_farmer()
        if game_utils.wait_for_turn_or_end_screen() == "TURN":
            self._attack_with_one_shotter()

    def _fight_one_shot_start(self):
        self._attack_with_one_shotter()
        game_utils.wait_for_turn()
        self._attack_with_cleaner()

    def _attack_with_cleaner(self):
        if (game_utils.is_unit_suppressed(self.CLEANER1)):
            log.info("Attacking with right Cleaner")
            game_utils.click_long(self.CLEANER2)
        else:
            log.info("Attacking with left Cleaner")
            game_utils.click_long(self.CLEANER1)
        game_utils.attack("ER1C3")
        os_utils.sleep(0.5) # Safe to sleep after attacking because of animation

    def _attack_with_one_shotter(self):
        log.info("Attacking with One-shotter")
        game_utils.click_long(self.ONESHOTTER)
        game_utils.attack(self.big_wasp_pos)
        os_utils.sleep(0.5) # Safe to sleep after attacking because of animation
    
    def _attack_with_farmer(self):
        log.info("Attacking with Farming Unit")
        game_utils.click_long(self.FARMER)
        game_utils.attack(self.big_wasp_pos)
        os_utils.sleep(0.5) # Safe to sleep after attacking because of animation

    def run(self):
        """
        Board is set up the following way:
        [-] [-] [C] [C] [O]
        [-] [-] [F] [-] [-]
            [-] [-] [-]
        
        Where 
            - C clears the board of enemies
            - O one-shots the wasp warrior,
            - F is the unit to be farmed with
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
            game_utils.wait_for_fight()

def stop():
    os_utils.stop_screencast()
    raise KeyboardInterrupt

if __name__ == "__main__":
    game_utils.get_input_priviliges()
    hotkey = pynput.keyboard.HotKey(pynput.keyboard.HotKey.parse("<ctrl>+m"), stop)
    try:
        with pynput.keyboard.Listener(on_press=hotkey.press, on_release=hotkey.release) as listener: # pyright: ignore [reportArgumentType]
            OneShot().run()
    except ConnectionClosedError:
        pass