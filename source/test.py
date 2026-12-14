from time import sleep
from log import log
import game_utils, os_utils, data_loader, common

def test():
    for i in range(1, 6):
        check = data_loader.context_checks[f"RaptorLordC{i}"]
        assert isinstance(check, common.RectCheck)
        if os_utils.check_any_pixel_in_rect(check):
            print(f"Raptor found {check}")

def main():
    log.setLevel("DEBUG")
    # game_utils.get_input_priviliges()
    sleep(1)
    data_loader.load_all()
    window = os_utils.get_active_window()
    os_utils.try_front_game()
    os_utils.init_screencast()

    # game_utils.move_pos((100, 100))
    print()
    test()
    print()

    sleep(1)
    os_utils.stop_screencast()
    os_utils.front_window(window)

if __name__ == "__main__":
    main()